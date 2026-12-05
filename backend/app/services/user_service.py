from __future__ import annotations

from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.assessment import TestAttempt
from app.models.content import Course
from app.models.progress import LessonProgress
from app.models.referral import Referral
from app.models.user import User, UserCourseUnlock
from app.services.subscription_service import get_user_premium_summary, has_active_premium
from app.services.utils import utcnow


async def get_user_by_telegram_id(
    session: AsyncSession, telegram_id: int
) -> Optional[User]:
    result = await session.execute(
        select(User).where(User.telegram_id == telegram_id)
    )
    return result.scalar_one_or_none()


async def get_or_create_user(
    session: AsyncSession,
    telegram_id: int,
    full_name: str,
    username: Optional[str] = None,
) -> tuple[User, bool]:
    """Get existing user or register new one. Returns (user, is_new_user)."""
    user = await get_user_by_telegram_id(session, telegram_id)
    now = utcnow()
    clean_name = (full_name or "Foydalanuvchi").strip()[:255]
    clean_username = username.lstrip("@").strip()[:64] if username else None

    if user is not None:
        changed = False
        if clean_name and user.full_name != clean_name:
            user.full_name = clean_name
            changed = True
        if user.username != clean_username:
            user.username = clean_username
            changed = True
        user.last_activity_at = now
        if changed:
            user.updated_at = now
        await session.flush()
        return user, False

    user = User(
        telegram_id=telegram_id,
        username=clean_username,
        full_name=clean_name,
        last_activity_at=now,
    )
    session.add(user)
    await session.flush()
    return user, True


async def get_unlocked_course_ids(session: AsyncSession, user: User) -> set[int]:
    ids: set[int] = set()
    if user.free_course_id is not None:
        ids.add(user.free_course_id)
    result = await session.execute(
        select(UserCourseUnlock.course_id).where(UserCourseUnlock.user_id == user.id)
    )
    for cid in result.scalars().all():
        ids.add(cid)
    return ids


async def check_course_access(
    session: AsyncSession, user: User, course: Course
) -> tuple[bool, str]:
    """Server-side verification of whether user can access course videos & tests."""
    if user.is_blocked:
        return False, "blocked"
    if course.is_free:
        return True, "free_platform"
    if user.free_course_id == course.id:
        return True, "claimed_free"

    unlock_res = await session.execute(
        select(UserCourseUnlock.id).where(
            UserCourseUnlock.user_id == user.id,
            UserCourseUnlock.course_id == course.id,
        )
    )
    if unlock_res.scalar_one_or_none() is not None:
        return True, "referral_unlocked"

    if await has_active_premium(session, user.id):
        return True, "premium"

    return False, "locked"


async def claim_free_course(
    session: AsyncSession, user_id: int, course_id: int
) -> tuple[bool, str]:
    """Claim one-time free course or use an earned extra free-course referral credit."""
    user_res = await session.execute(select(User).where(User.id == user_id))
    user = user_res.scalar_one_or_none()
    if user is None:
        return False, "Foydalanuvchi topilmadi."

    course_res = await session.execute(
        select(Course).where(Course.id == course_id, Course.is_active.is_(True))
    )
    course = course_res.scalar_one_or_none()
    if course is None:
        return False, "Tanlangan darslik topilmadi yoki faol emas."

    if course.is_free:
        return (
            False,
            "Bu darslik barcha uchun bepul. Iltimos, bepul imkoniyatingizni pullik (Premium) darslikni ochish uchun tanlang.",
        )

    unlocked_ids = await get_unlocked_course_ids(session, user)
    if course.id in unlocked_ids:
        return False, "Bu darslik sizda allaqachon ochilgan."

    now = utcnow()
    if user.free_course_id is None:
        user.free_course_id = course.id
        user.free_course_claimed_at = now
        user.updated_at = now
        await session.flush()
        return (
            True,
            f"🎁 Tabriklaymiz! «{course.title}» bepul darsligi sizning hisobingizga biriktirildi.",
        )

    if user.extra_free_course_credits > 0:
        session.add(
            UserCourseUnlock(
                user_id=user.id,
                course_id=course.id,
                source="referral_bonus",
            )
        )
        user.extra_free_course_credits -= 1
        user.updated_at = now
        await session.flush()
        return (
            True,
            f"🎯 Referal bonusingiz orqali «{course.title}» darsligi ochildi!",
        )

    return (
        False,
        "Siz bir martalik bepul darslik olish imkoniyatidan allaqachon foydalangansiz.",
    )


async def get_user_profile_stats(session: AsyncSession, user: User) -> dict:
    """Aggregate all profile metrics required for bot & admin detail view."""
    premium_info = await get_user_premium_summary(session, user.id)

    watched_res = await session.execute(
        select(func.count(LessonProgress.id)).where(
            LessonProgress.user_id == user.id,
            LessonProgress.is_completed.is_(True),
        )
    )
    completed_lessons_count = watched_res.scalar_one() or 0

    started_res = await session.execute(
        select(func.count(LessonProgress.id)).where(LessonProgress.user_id == user.id)
    )
    started_lessons_count = started_res.scalar_one() or 0

    attempts_res = await session.execute(
        select(
            func.count(TestAttempt.id),
            func.coalesce(func.avg(TestAttempt.score_percent), 0.0),
        ).where(
            TestAttempt.user_id == user.id,
            TestAttempt.status == "completed",
        )
    )
    attempts_row = attempts_res.one()
    test_attempts_count = attempts_row[0] or 0
    avg_test_score = round(float(attempts_row[1] or 0.0), 1)

    ref_res = await session.execute(
        select(func.count(Referral.id)).where(
            Referral.referrer_id == user.id,
            Referral.is_qualified.is_(True),
        )
    )
    referrals_count = ref_res.scalar_one() or 0

    free_course_title = user.free_course.title if user.free_course else None

    return {
        "user": user,
        "is_premium": premium_info["is_premium"],
        "premium_source": premium_info["source"],
        "premium_started_at": premium_info["started_at"],
        "premium_expires_at": premium_info["expires_at"],
        "days_remaining": premium_info["days_remaining"],
        "free_course_title": free_course_title,
        "completed_lessons_count": completed_lessons_count,
        "started_lessons_count": started_lessons_count,
        "test_attempts_count": test_attempts_count,
        "average_test_score": avg_test_score,
        "referrals_count": referrals_count,
    }
