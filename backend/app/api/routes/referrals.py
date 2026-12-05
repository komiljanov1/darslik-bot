from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_client_ip, get_current_admin
from app.core.database import get_db
from app.models.admin import AdminUser
from app.models.referral import Referral, ReferralReward
from app.models.user import User
from app.schemas.admin import (
    ManualRewardRequest,
    ReferralOverviewOut,
    ReferralRewardOut,
    TopReferrerOut,
)
from app.services.admin_service import record_audit_log
from app.services.subscription_service import activate_or_extend_subscription
from app.services.utils import utcnow

router = APIRouter(prefix="/referrals", tags=["Referal tizimi"])


@router.get("/overview", response_model=ReferralOverviewOut)
async def get_referrals_overview(
    session: AsyncSession = Depends(get_db),
    _: AdminUser = Depends(get_current_admin),
) -> ReferralOverviewOut:
    total_referrals = (
        await session.execute(select(func.count(Referral.id)))
    ).scalar_one() or 0
    qualified_referrals = (
        await session.execute(
            select(func.count(Referral.id)).where(Referral.is_qualified.is_(True))
        )
    ).scalar_one() or 0
    total_rewards_granted = (
        await session.execute(
            select(func.count(ReferralReward.id)).where(ReferralReward.status == "granted")
        )
    ).scalar_one() or 0

    bonus_30 = (
        await session.execute(
            select(func.count(ReferralReward.id)).where(
                ReferralReward.reward_type == "premium_30d",
                ReferralReward.status == "granted",
            )
        )
    ).scalar_one() or 0
    bonus_90 = (
        await session.execute(
            select(func.count(ReferralReward.id)).where(
                ReferralReward.reward_type == "premium_90d",
                ReferralReward.status == "granted",
            )
        )
    ).scalar_one() or 0
    bonus_course = (
        await session.execute(
            select(func.count(ReferralReward.id)).where(
                ReferralReward.reward_type == "extra_free_course",
                ReferralReward.status == "granted",
            )
        )
    ).scalar_one() or 0

    top_rows = (
        await session.execute(
            select(
                User.id,
                User.telegram_id,
                User.full_name,
                User.username,
                func.count(Referral.id).label("ref_count"),
            )
            .join(Referral, Referral.referrer_id == User.id)
            .where(Referral.is_qualified.is_(True))
            .group_by(User.id, User.telegram_id, User.full_name, User.username)
            .order_by(func.count(Referral.id).desc())
            .limit(20)
        )
    ).all()

    top_referrers: list[TopReferrerOut] = []
    for uid, tg_id, fname, uname, r_count in top_rows:
        rw_count = (
            await session.execute(
                select(func.count(ReferralReward.id)).where(
                    ReferralReward.user_id == uid, ReferralReward.status == "granted"
                )
            )
        ).scalar_one() or 0
        top_referrers.append(
            TopReferrerOut(
                user_id=uid,
                telegram_id=tg_id,
                full_name=fname,
                username=uname,
                referral_count=r_count,
                rewards_count=rw_count,
            )
        )

    rewards_res = await session.execute(
        select(ReferralReward).order_by(ReferralReward.granted_at.desc()).limit(50)
    )
    recent_rewards = [
        ReferralRewardOut(
            id=rw.id,
            user_id=rw.user_id,
            user_full_name=rw.user.full_name if rw.user else "",
            user_telegram_id=rw.user.telegram_id if rw.user else None,
            milestone_count=rw.milestone_count,
            reward_type=rw.reward_type,
            reward_value=rw.reward_value,
            status=rw.status,
            notes=rw.notes,
            granted_at=rw.granted_at,
        )
        for rw in rewards_res.scalars().all()
    ]

    return ReferralOverviewOut(
        total_referrals=total_referrals,
        qualified_referrals=qualified_referrals,
        total_rewards_granted=total_rewards_granted,
        bonus_premium_30d_count=bonus_30,
        bonus_premium_90d_count=bonus_90,
        bonus_extra_course_count=bonus_course,
        top_referrers=top_referrers,
        recent_rewards=recent_rewards,
    )


@router.post("/rewards/grant", response_model=ReferralRewardOut)
async def grant_manual_reward(
    payload: ManualRewardRequest,
    request: Request,
    session: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(get_current_admin),
) -> ReferralRewardOut:
    user = (
        await session.execute(select(User).where(User.id == payload.user_id))
    ).scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=404, detail="Foydalanuvchi topilmadi.")

    now = utcnow()
    # Use a distinct negative/timestamped milestone count to avoid colliding with auto-milestones 3/5/10
    manual_milestone = -int(now.timestamp())
    reward = ReferralReward(
        user_id=user.id,
        milestone_count=manual_milestone,
        reward_type="extra_free_course" if payload.reward_type == "extra_free_course" else "manual",
        reward_value=payload.reward_value,
        status="granted",
        notes=payload.notes,
        granted_at=now,
    )
    session.add(reward)

    if payload.reward_type == "extra_free_course":
        user.extra_free_course_credits += payload.reward_value
    else:
        await activate_or_extend_subscription(
            session=session,
            user_id=user.id,
            days=payload.reward_value,
            source="referral_bonus",
            plan_name=f"Qo‘lda berilgan referal bonusi ({payload.reward_value} kun)",
            notes=payload.notes,
        )

    await record_audit_log(
        session=session,
        admin_user_id=admin.id,
        actor_name=admin.username,
        action="grant_referral_reward",
        entity_type="referral_reward",
        entity_id=user.id,
        details=payload.model_dump(),
        ip_address=get_client_ip(request),
    )
    await session.commit()
    return ReferralRewardOut(
        id=reward.id,
        user_id=user.id,
        user_full_name=user.full_name,
        user_telegram_id=user.telegram_id,
        milestone_count=reward.milestone_count,
        reward_type=reward.reward_type,
        reward_value=reward.reward_value,
        status=reward.status,
        notes=reward.notes,
        granted_at=reward.granted_at,
    )


@router.post("/rewards/{reward_id}/revoke")
async def revoke_reward(
    reward_id: int,
    request: Request,
    session: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(get_current_admin),
) -> dict:
    reward = (
        await session.execute(
            select(ReferralReward).where(ReferralReward.id == reward_id)
        )
    ).scalar_one_or_none()
    if reward is None:
        raise HTTPException(status_code=404, detail="Bonus topilmadi.")
    if reward.status == "revoked":
        return {"status": "already_revoked"}

    reward.status = "revoked"
    if reward.reward_type == "extra_free_course" and reward.user:
        reward.user.extra_free_course_credits = max(
            0, reward.user.extra_free_course_credits - reward.reward_value
        )

    await record_audit_log(
        session=session,
        admin_user_id=admin.id,
        actor_name=admin.username,
        action="revoke_referral_reward",
        entity_type="referral_reward",
        entity_id=reward.id,
        ip_address=get_client_ip(request),
    )
    await session.commit()
    return {"status": "revoked"}
