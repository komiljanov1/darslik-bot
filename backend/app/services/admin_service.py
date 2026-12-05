from __future__ import annotations

from datetime import timedelta
from typing import Any, Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import hash_password, verify_password
from app.models.admin import AdminUser, AuditLog
from app.models.assessment import TestAttempt
from app.models.billing import Payment, Subscription
from app.models.content import Course, Lesson, Subject
from app.models.progress import LessonProgress
from app.models.referral import Referral
from app.models.user import User
from app.services.utils import ensure_utc, utcnow


async def record_audit_log(
    session: AsyncSession,
    actor_name: str,
    action: str,
    entity_type: str,
    entity_id: Optional[str | int] = None,
    details: Optional[dict[str, Any]] = None,
    admin_user_id: Optional[int] = None,
    ip_address: Optional[str] = None,
) -> AuditLog:
    log = AuditLog(
        admin_user_id=admin_user_id,
        actor_name=actor_name,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id) if entity_id is not None else None,
        details=details,
        ip_address=ip_address,
        created_at=utcnow(),
    )
    session.add(log)
    await session.flush()
    return log


async def authenticate_admin(
    session: AsyncSession, username: str, password: str
) -> Optional[AdminUser]:
    res = await session.execute(
        select(AdminUser).where(
            AdminUser.username == username.strip(),
            AdminUser.is_active.is_(True),
        )
    )
    admin = res.scalar_one_or_none()
    if admin is None:
        return None
    if not verify_password(password, admin.password_hash):
        return None
    admin.last_login_at = utcnow()
    await session.flush()
    return admin


async def ensure_default_admin(session: AsyncSession) -> AdminUser:
    res = await session.execute(
        select(AdminUser).where(AdminUser.username == settings.ADMIN_DEFAULT_USERNAME)
    )
    admin = res.scalar_one_or_none()
    if admin is not None:
        return admin
    admin = AdminUser(
        username=settings.ADMIN_DEFAULT_USERNAME,
        full_name=settings.ADMIN_DEFAULT_FULLNAME,
        password_hash=hash_password(settings.ADMIN_DEFAULT_PASSWORD),
        role="superadmin",
        is_active=True,
    )
    session.add(admin)
    await session.flush()
    return admin


async def get_dashboard_statistics(session: AsyncSession) -> dict[str, Any]:
    now = utcnow()
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)

    total_users = (await session.execute(select(func.count(User.id)))).scalar_one() or 0
    today_new_users = (
        await session.execute(
            select(func.count(User.id)).where(User.created_at >= today_start)
        )
    ).scalar_one() or 0

    free_course_claimers = (
        await session.execute(
            select(func.count(User.id)).where(User.free_course_id.is_not(None))
        )
    ).scalar_one() or 0

    active_subscriptions = (
        await session.execute(
            select(func.count(Subscription.id)).where(
                Subscription.status == "active",
                Subscription.expires_at > now,
            )
        )
    ).scalar_one() or 0

    active_premium_users = (
        await session.execute(
            select(func.count(func.distinct(Subscription.user_id))).where(
                Subscription.status == "active",
                Subscription.expires_at > now,
            )
        )
    ).scalar_one() or 0

    paid_premium_users = (
        await session.execute(
            select(func.count(func.distinct(Subscription.user_id))).where(
                Subscription.status == "active",
                Subscription.expires_at > now,
                Subscription.source == "paid",
            )
        )
    ).scalar_one() or 0

    bonus_premium_users = (
        await session.execute(
            select(func.count(func.distinct(Subscription.user_id))).where(
                Subscription.status == "active",
                Subscription.expires_at > now,
                Subscription.source == "referral_bonus",
            )
        )
    ).scalar_one() or 0

    total_real_revenue_uzs = (
        await session.execute(
            select(func.coalesce(func.sum(Payment.amount_uzs), 0)).where(
                Payment.status == "paid",
                Payment.is_demo.is_(False),
            )
        )
    ).scalar_one() or 0

    total_demo_revenue_uzs = (
        await session.execute(
            select(func.coalesce(func.sum(Payment.amount_uzs), 0)).where(
                Payment.status == "paid",
                Payment.is_demo.is_(True),
            )
        )
    ).scalar_one() or 0

    total_referrals = (
        await session.execute(
            select(func.count(Referral.id)).where(Referral.is_qualified.is_(True))
        )
    ).scalar_one() or 0

    test_stats_row = (
        await session.execute(
            select(
                func.count(TestAttempt.id),
                func.coalesce(func.avg(TestAttempt.score_percent), 0.0),
            ).where(TestAttempt.status == "completed")
        )
    ).one()
    total_test_attempts = test_stats_row[0] or 0
    average_test_score = round(float(test_stats_row[1] or 0.0), 1)

    total_lessons_completed = (
        await session.execute(
            select(func.count(LessonProgress.id)).where(
                LessonProgress.is_completed.is_(True)
            )
        )
    ).scalar_one() or 0

    # Last 14 days daily registrations & real revenue
    start_14d = today_start - timedelta(days=13)
    users_14d = (
        await session.execute(
            select(User.created_at).where(User.created_at >= start_14d)
        )
    ).scalars().all()
    payments_14d = (
        await session.execute(
            select(Payment.paid_at, Payment.amount_uzs).where(
                Payment.status == "paid",
                Payment.is_demo.is_(False),
                Payment.paid_at >= start_14d,
            )
        )
    ).all()

    daily_users_map: dict[str, int] = {}
    daily_rev_map: dict[str, int] = {}
    for offset in range(14):
        day_str = (start_14d + timedelta(days=offset)).strftime("%Y-%m-%d")
        daily_users_map[day_str] = 0
        daily_rev_map[day_str] = 0

    for dt in users_14d:
        aware = ensure_utc(dt)
        if aware:
            key = aware.strftime("%Y-%m-%d")
            if key in daily_users_map:
                daily_users_map[key] += 1

    for paid_at, amt in payments_14d:
        aware = ensure_utc(paid_at)
        if aware:
            key = aware.strftime("%Y-%m-%d")
            if key in daily_rev_map:
                daily_rev_map[key] += int(amt or 0)

    daily_metrics = [
        {
            "date": day_str[5:],
            "new_users": daily_users_map[day_str],
            "revenue_uzs": daily_rev_map[day_str],
        }
        for day_str in sorted(daily_users_map.keys())
    ]

    # Top subjects by learners & completed lessons
    subjects_res = await session.execute(
        select(Subject).where(Subject.is_active.is_(True)).order_by(Subject.sort_order.asc())
    )
    subjects = list(subjects_res.scalars().all())
    top_subjects: list[dict[str, Any]] = []
    for subj in subjects:
        row = (
            await session.execute(
                select(
                    func.count(func.distinct(LessonProgress.user_id)),
                    func.count(LessonProgress.id),
                )
                .join(Lesson, LessonProgress.lesson_id == Lesson.id)
                .join(Course, Lesson.course_id == Course.id)
                .where(
                    Course.subject_id == subj.id,
                    LessonProgress.is_completed.is_(True),
                )
            )
        ).one()
        top_subjects.append(
            {
                "subject_id": subj.id,
                "subject_name": subj.name,
                "icon": subj.icon,
                "active_learners": row[0] or 0,
                "completed_lessons": row[1] or 0,
            }
        )
    top_subjects.sort(
        key=lambda x: (x["completed_lessons"], x["active_learners"]), reverse=True
    )

    return {
        "total_users": total_users,
        "today_new_users": today_new_users,
        "active_premium_users": active_premium_users,
        "paid_premium_users": paid_premium_users,
        "bonus_premium_users": bonus_premium_users,
        "free_course_claimers": free_course_claimers,
        "total_real_revenue_uzs": int(total_real_revenue_uzs),
        "total_demo_revenue_uzs": int(total_demo_revenue_uzs),
        "active_subscriptions": active_subscriptions,
        "total_referrals": total_referrals,
        "total_test_attempts": total_test_attempts,
        "average_test_score": average_test_score,
        "total_lessons_completed": total_lessons_completed,
        "daily_metrics": daily_metrics,
        "top_subjects": top_subjects[:8],
    }
