from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import BigInteger, cast, or_, select, String
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_client_ip, get_current_admin
from app.core.database import get_db
from app.models.admin import AdminUser
from app.models.assessment import TestAttempt
from app.models.user import User
from app.schemas.billing import SubscriptionGrantRequest, SubscriptionOut
from app.schemas.user import UserDetailOut, UserOut, UserTestAttemptSummary
from app.services.admin_service import record_audit_log
from app.services.notification_service import send_telegram_message_safe
from app.services.subscription_service import (
    activate_or_extend_subscription,
    revoke_user_subscriptions,
)
from app.services.user_service import get_user_profile_stats
from app.services.utils import format_dt_uz

router = APIRouter(prefix="/users", tags=["Foydalanuvchilar"])


def _to_user_out(stats: dict) -> UserOut:
    u: User = stats["user"]
    return UserOut(
        id=u.id,
        telegram_id=u.telegram_id,
        username=u.username,
        full_name=u.full_name,
        free_course_id=u.free_course_id,
        free_course_title=stats["free_course_title"],
        extra_free_course_credits=u.extra_free_course_credits,
        is_premium=stats["is_premium"],
        premium_source=stats["premium_source"],
        premium_started_at=stats["premium_started_at"],
        premium_expires_at=stats["premium_expires_at"],
        completed_lessons_count=stats["completed_lessons_count"],
        test_attempts_count=stats["test_attempts_count"],
        average_test_score=stats["average_test_score"],
        referrals_count=stats["referrals_count"],
        is_blocked=u.is_blocked,
        last_activity_at=u.last_activity_at,
        created_at=u.created_at,
    )


@router.get("", response_model=list[UserOut])
async def list_users(
    q: Optional[str] = Query(default=None),
    premium: str = Query(default="all", pattern="^(all|active|free)$"),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    session: AsyncSession = Depends(get_db),
    _: AdminUser = Depends(get_current_admin),
) -> list[UserOut]:
    stmt = select(User).order_by(User.created_at.desc(), User.id.desc())
    if q:
        term = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                User.full_name.ilike(term),
                User.username.ilike(term),
                cast(User.telegram_id, String).ilike(term),
            )
        )
    users = list((await session.execute(stmt.offset(offset).limit(limit))).scalars().all())
    results: list[UserOut] = []
    for u in users:
        stats = await get_user_profile_stats(session, u)
        if premium == "active" and not stats["is_premium"]:
            continue
        if premium == "free" and stats["is_premium"]:
            continue
        results.append(_to_user_out(stats))
    return results


@router.get("/{user_id}", response_model=UserDetailOut)
async def get_user_detail(
    user_id: int,
    session: AsyncSession = Depends(get_db),
    _: AdminUser = Depends(get_current_admin),
) -> UserDetailOut:
    user = (await session.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=404, detail="Foydalanuvchi topilmadi.")
    stats = await get_user_profile_stats(session, user)
    base = _to_user_out(stats)

    attempts_res = await session.execute(
        select(TestAttempt)
        .where(TestAttempt.user_id == user.id, TestAttempt.status == "completed")
        .order_by(TestAttempt.completed_at.desc())
        .limit(10)
    )
    recent_attempts = [
        UserTestAttemptSummary(
            id=a.id,
            test_id=a.test_id,
            test_title=a.test.title if a.test else f"Test #{a.test_id}",
            total_questions=a.total_questions,
            correct_answers=a.correct_answers,
            wrong_answers=a.wrong_answers,
            score_percent=a.score_percent,
            completed_at=a.completed_at,
        )
        for a in attempts_res.scalars().all()
    ]
    unlocked_titles = [
        uc.course.title for uc in user.unlocked_courses if uc.course is not None
    ]
    return UserDetailOut(
        **base.model_dump(),
        unlocked_course_titles=unlocked_titles,
        recent_attempts=recent_attempts,
    )


@router.post("/{user_id}/premium/grant", response_model=SubscriptionOut)
async def grant_or_extend_premium(
    user_id: int,
    payload: SubscriptionGrantRequest,
    request: Request,
    session: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(get_current_admin),
) -> SubscriptionOut:
    user = (await session.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=404, detail="Foydalanuvchi topilmadi.")

    sub = await activate_or_extend_subscription(
        session=session,
        user_id=user.id,
        days=payload.days,
        source="admin_grant",
        plan_name=f"Premium ({payload.days} kun - Admin)",
        notes=payload.notes,
    )
    await record_audit_log(
        session=session,
        admin_user_id=admin.id,
        actor_name=admin.username,
        action="grant_premium",
        entity_type="user",
        entity_id=user.id,
        details={"days": payload.days, "notes": payload.notes},
        ip_address=get_client_ip(request),
    )
    await session.commit()

    await send_telegram_message_safe(
        user.telegram_id,
        f"🎉 <b>Sizga ⭐ Premium obuna faollashtirildi!</b>\n\n"
        f"• Muddat: <b>{payload.days} kun</b>\n"
        f"• Tugash sanasi: <b>{format_dt_uz(sub.expires_at)}</b>\n\n"
        "Barcha darsliklar va testlardan cheklovsiz foydalanishingiz mumkin!",
    )
    return SubscriptionOut.model_validate(sub)


@router.post("/{user_id}/premium/revoke")
async def revoke_premium(
    user_id: int,
    request: Request,
    session: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(get_current_admin),
) -> dict:
    user = (await session.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=404, detail="Foydalanuvchi topilmadi.")

    revoked_count = await revoke_user_subscriptions(
        session, user.id, notes=f"Admin {admin.username} tomonidan bekor qilindi"
    )
    await record_audit_log(
        session=session,
        admin_user_id=admin.id,
        actor_name=admin.username,
        action="revoke_premium",
        entity_type="user",
        entity_id=user.id,
        details={"revoked_subscriptions": revoked_count},
        ip_address=get_client_ip(request),
    )
    await session.commit()
    return {"revoked": revoked_count}


@router.post("/{user_id}/block")
async def toggle_user_block(
    user_id: int,
    request: Request,
    session: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(get_current_admin),
) -> dict:
    user = (await session.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=404, detail="Foydalanuvchi topilmadi.")
    user.is_blocked = not user.is_blocked
    await record_audit_log(
        session=session,
        admin_user_id=admin.id,
        actor_name=admin.username,
        action="toggle_block_user",
        entity_type="user",
        entity_id=user.id,
        details={"is_blocked": user.is_blocked},
        ip_address=get_client_ip(request),
    )
    await session.commit()
    return {"user_id": user.id, "is_blocked": user.is_blocked}
