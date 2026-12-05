from __future__ import annotations

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.content import Course
from app.services.referral_service import (
    get_user_referral_stats,
    process_referral_on_start,
)
from app.services.subscription_service import get_user_premium_summary
from app.services.user_service import claim_free_course, get_or_create_user


@pytest.mark.asyncio
async def test_referral_anti_abuse_and_milestones(db_session: AsyncSession) -> None:
    referrer, _ = await get_or_create_user(db_session, 7000, "Referrer")

    # 1. Self-referral rejected
    self_res = await process_referral_on_start(
        db_session, referrer, is_new_user=True, referrer_telegram_id=7000
    )
    assert self_res["recorded"] is False

    # 2. Existing user restarting with ref link rejected
    existing_u, _ = await get_or_create_user(db_session, 7001, "Old User")
    old_res = await process_referral_on_start(
        db_session, existing_u, is_new_user=False, referrer_telegram_id=7000
    )
    assert old_res["recorded"] is False

    # 3. Invite 10 genuinely new users and check milestones at 3, 5, 10
    for i in range(1, 11):
        new_u, is_new = await get_or_create_user(db_session, 8000 + i, f"Friend {i}")
        assert is_new is True
        res = await process_referral_on_start(
            db_session, new_u, is_new_user=True, referrer_telegram_id=7000
        )
        assert res["recorded"] is True
        if i == 3:
            assert any(r["reward_type"] == "extra_free_course" for r in res["new_rewards"])
        if i == 5:
            assert any(r["reward_type"] == "premium_30d" for r in res["new_rewards"])
        if i == 10:
            assert any(r["reward_type"] == "premium_90d" for r in res["new_rewards"])

        # Duplicate referral attempt for same user fails
        dup = await process_referral_on_start(
            db_session, new_u, is_new_user=True, referrer_telegram_id=7000
        )
        assert dup["recorded"] is False

    stats = await get_user_referral_stats(db_session, referrer)
    assert stats["qualified_count"] == 10
    assert stats["rewards_count"] == 3
    assert stats["extra_free_course_credits"] == 1

    # Bonus premium should be active with 120 days (30 + 90) and source='referral_bonus'
    prem = await get_user_premium_summary(db_session, referrer.id)
    assert prem["is_premium"] is True
    assert prem["source"] == "referral_bonus"
    assert prem["days_remaining"] >= 119

    # Referrer can claim 1 initial free course + 1 bonus extra free course!
    courses = list((await db_session.execute(select(Course))).scalars().all())
    ok1, _ = await claim_free_course(db_session, referrer.id, courses[0].id)
    ok2, _ = await claim_free_course(db_session, referrer.id, courses[1].id)
    ok3, _ = await claim_free_course(db_session, referrer.id, courses[2].id)
    assert ok1 is True and ok2 is True and ok3 is False
