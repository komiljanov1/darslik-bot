from __future__ import annotations

from datetime import timedelta

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.content import Course, Subject
from app.services.subscription_service import (
    activate_or_extend_subscription,
    expire_overdue_subscriptions,
)
from app.services.user_service import (
    check_course_access,
    claim_free_course,
    get_or_create_user,
)
from app.services.utils import utcnow


@pytest.mark.asyncio
async def test_free_course_claim_once_and_access_control(
    db_session: AsyncSession,
) -> None:
    subjects = list((await db_session.execute(select(Subject))).scalars().all())
    assert len(subjects) == 12

    courses = list(
        (await db_session.execute(select(Course).order_by(Course.id.asc())))
        .scalars()
        .all()
    )
    course_a, course_b = courses[0], courses[1]

    user, is_new = await get_or_create_user(
        db_session, telegram_id=100100100, full_name="Ali Valiyev", username="ali_v"
    )
    assert is_new is True

    # Initially locked for all courses
    ok_a, reason_a = await check_course_access(db_session, user, course_a)
    assert ok_a is False
    assert reason_a == "locked"

    # Claim first free course
    ok_claim, _ = await claim_free_course(db_session, user.id, course_a.id)
    assert ok_claim is True
    await db_session.commit()

    # Access granted to claimed course, denied to second course
    ok_a2, reason_a2 = await check_course_access(db_session, user, course_a)
    ok_b, _ = await check_course_access(db_session, user, course_b)
    assert ok_a2 is True and reason_a2 == "claimed_free"
    assert ok_b is False

    # Simulated bot restart: re-fetch user by Telegram ID
    same_user, is_new_again = await get_or_create_user(
        db_session, telegram_id=100100100, full_name="Ali Valiyev", username="ali_v"
    )
    assert is_new_again is False

    # Cannot claim a second free course
    ok_claim_2, msg_2 = await claim_free_course(db_session, same_user.id, course_b.id)
    assert ok_claim_2 is False
    assert "allaqachon" in msg_2


@pytest.mark.asyncio
async def test_premium_unlocks_all_and_locks_on_expiry(
    db_session: AsyncSession,
) -> None:
    courses = list((await db_session.execute(select(Course))).scalars().all())
    user, _ = await get_or_create_user(
        db_session, telegram_id=200200200, full_name="Zarina Karimova"
    )

    sub = await activate_or_extend_subscription(
        db_session, user_id=user.id, days=365, source="paid"
    )
    await db_session.commit()

    for c in courses[:3]:
        ok, reason = await check_course_access(db_session, user, c)
        assert ok is True
        assert reason == "premium"

    # Simulate expiration
    sub.expires_at = utcnow() - timedelta(minutes=5)
    await db_session.flush()
    expired = await expire_overdue_subscriptions(db_session)
    assert len(expired) == 1

    ok_after, reason_after = await check_course_access(db_session, user, courses[0])
    assert ok_after is False
    assert reason_after == "locked"
