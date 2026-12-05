from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.referral import Referral, ReferralReward
from app.models.user import User
from app.services.subscription_service import activate_or_extend_subscription
from app.services.utils import utcnow

REFERRAL_MILESTONES: list[tuple[int, str, int, str]] = [
    (3, "extra_free_course", 1, "1 ta qo‘shimcha bepul darslik"),
    (5, "premium_30d", 30, "30 kunlik Premium obuna"),
    (10, "premium_90d", 90, "90 kunlik Premium obuna"),
]


async def get_qualified_referral_count(session: AsyncSession, user_id: int) -> int:
    res = await session.execute(
        select(func.count(Referral.id)).where(
            Referral.referrer_id == user_id,
            Referral.is_qualified.is_(True),
        )
    )
    return res.scalar_one() or 0


async def get_user_referral_stats(session: AsyncSession, user: User) -> dict:
    total_invited = (
        await session.execute(
            select(func.count(Referral.id)).where(Referral.referrer_id == user.id)
        )
    ).scalar_one() or 0

    qualified_count = await get_qualified_referral_count(session, user.id)

    rewards_res = await session.execute(
        select(ReferralReward)
        .where(
            ReferralReward.user_id == user.id,
            ReferralReward.status == "granted",
        )
        .order_by(ReferralReward.granted_at.desc())
    )
    rewards = list(rewards_res.scalars().all())

    return {
        "total_invited": total_invited,
        "qualified_count": qualified_count,
        "rewards_count": len(rewards),
        "rewards": rewards,
        "extra_free_course_credits": user.extra_free_course_credits,
    }


async def process_referral_on_start(
    session: AsyncSession,
    user: User,
    is_new_user: bool,
    referrer_telegram_id: int | None,
) -> dict:
    """
    Validate and record referral strictly for newly registered users.
    Enforces:
    - Only new users count
    - No self-referral
    - Only one referrer per user
    - Idempotent milestone bonuses (3, 5, 10)
    """
    if not is_new_user or referrer_telegram_id is None:
        return {"recorded": False, "referrer": None, "new_rewards": []}

    if referrer_telegram_id == user.telegram_id:
        return {"recorded": False, "referrer": None, "new_rewards": []}

    existing_ref = (
        await session.execute(
            select(Referral.id).where(Referral.referred_user_id == user.id)
        )
    ).scalar_one_or_none()
    if existing_ref is not None:
        return {"recorded": False, "referrer": None, "new_rewards": []}

    referrer = (
        await session.execute(
            select(User).where(User.telegram_id == referrer_telegram_id)
        )
    ).scalar_one_or_none()
    if referrer is None or referrer.id == user.id or referrer.is_blocked:
        return {"recorded": False, "referrer": None, "new_rewards": []}

    referral = Referral(
        referrer_id=referrer.id,
        referred_user_id=user.id,
        is_qualified=True,
        created_at=utcnow(),
    )
    session.add(referral)
    await session.flush()

    qualified_count = await get_qualified_referral_count(session, referrer.id)
    new_rewards: list[dict] = []

    for milestone_count, reward_type, reward_value, label in REFERRAL_MILESTONES:
        if qualified_count < milestone_count:
            continue
        exists_reward = (
            await session.execute(
                select(ReferralReward.id).where(
                    ReferralReward.user_id == referrer.id,
                    ReferralReward.milestone_count == milestone_count,
                    ReferralReward.reward_type == reward_type,
                )
            )
        ).scalar_one_or_none()
        if exists_reward is not None:
            continue

        reward = ReferralReward(
            user_id=referrer.id,
            milestone_count=milestone_count,
            reward_type=reward_type,
            reward_value=reward_value,
            status="granted",
            notes=f"{milestone_count} ta referal sharti bajarildi",
            granted_at=utcnow(),
        )
        session.add(reward)

        if reward_type == "extra_free_course":
            referrer.extra_free_course_credits += reward_value
        elif reward_type in ("premium_30d", "premium_90d"):
            await activate_or_extend_subscription(
                session,
                user_id=referrer.id,
                days=reward_value,
                source="referral_bonus",
                plan_name=f"Referal bonus ({reward_value} kun)",
                notes=f"{milestone_count} ta do'st taklifi uchun avtomatik bonus",
            )

        new_rewards.append(
            {
                "milestone": milestone_count,
                "reward_type": reward_type,
                "reward_value": reward_value,
                "label": label,
            }
        )

    await session.flush()
    return {
        "recorded": True,
        "referrer": referrer,
        "qualified_count": qualified_count,
        "new_rewards": new_rewards,
    }
