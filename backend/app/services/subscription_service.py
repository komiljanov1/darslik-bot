from __future__ import annotations

from datetime import datetime, timedelta
from typing import Optional

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.billing import Subscription
from app.services.utils import ensure_utc, utcnow


async def sync_user_expired_subscriptions(session: AsyncSession, user_id: int) -> None:
    """Mark overdue active subscriptions for a user as expired."""
    now = utcnow()
    await session.execute(
        update(Subscription)
        .where(
            Subscription.user_id == user_id,
            Subscription.status == "active",
            Subscription.expires_at <= now,
        )
        .values(status="expired", updated_at=now)
    )


async def get_active_subscription(
    session: AsyncSession, user_id: int
) -> Optional[Subscription]:
    """Return the active subscription with the furthest expiration date."""
    await sync_user_expired_subscriptions(session, user_id)
    now = utcnow()
    result = await session.execute(
        select(Subscription)
        .where(
            Subscription.user_id == user_id,
            Subscription.status == "active",
            Subscription.expires_at > now,
        )
        .order_by(Subscription.expires_at.desc(), Subscription.id.desc())
        .limit(1)
    )
    return result.scalar_one_or_none()


async def get_user_premium_summary(session: AsyncSession, user_id: int) -> dict:
    """Compute effective premium window across all active subscriptions."""
    await sync_user_expired_subscriptions(session, user_id)
    now = utcnow()
    result = await session.execute(
        select(Subscription)
        .where(
            Subscription.user_id == user_id,
            Subscription.status == "active",
            Subscription.expires_at > now,
        )
        .order_by(Subscription.started_at.asc(), Subscription.id.asc())
    )
    active_subs = list(result.scalars().all())
    if not active_subs:
        return {
            "is_premium": False,
            "source": None,
            "started_at": None,
            "expires_at": None,
            "days_remaining": 0,
            "active_subscription": None,
        }

    earliest_start = min(ensure_utc(s.started_at) for s in active_subs)
    latest_sub = max(active_subs, key=lambda s: ensure_utc(s.expires_at) or now)
    latest_end = ensure_utc(latest_sub.expires_at) or now
    days_remaining = max(0, (latest_end - now).days + (1 if (latest_end - now).seconds > 0 else 0))

    # Prioritize 'paid' in summary label if user has an active paid subscription
    sources = {s.source for s in active_subs}
    if "paid" in sources:
        effective_source = "paid"
    elif "referral_bonus" in sources:
        effective_source = "referral_bonus"
    elif "admin_grant" in sources:
        effective_source = "admin_grant"
    else:
        effective_source = latest_sub.source

    return {
        "is_premium": True,
        "source": effective_source,
        "started_at": earliest_start,
        "expires_at": latest_end,
        "days_remaining": days_remaining,
        "active_subscription": latest_sub,
    }


async def has_active_premium(session: AsyncSession, user_id: int) -> bool:
    sub = await get_active_subscription(session, user_id)
    return sub is not None


async def activate_or_extend_subscription(
    session: AsyncSession,
    user_id: int,
    days: int = settings.PREMIUM_DURATION_DAYS,
    source: str = "paid",
    payment_id: Optional[int] = None,
    plan_name: Optional[str] = None,
    notes: Optional[str] = None,
) -> Subscription:
    """Activate a new subscription or stack onto current active expiration date."""
    now = utcnow()
    current = await get_active_subscription(session, user_id)
    if current is not None:
        current_end = ensure_utc(current.expires_at) or now
        start_anchor = max(now, current_end)
        # Prevent duplicate reminders on older active rows once extended
        current.reminder_7d_sent = True
        current.reminder_3d_sent = True
    else:
        start_anchor = now

    expires_at = start_anchor + timedelta(days=days)
    sub = Subscription(
        user_id=user_id,
        plan_name=plan_name or f"Premium {days} kun",
        source=source,
        status="active",
        started_at=now if current is None else start_anchor,
        expires_at=expires_at,
        payment_id=payment_id,
        notes=notes,
        reminder_7d_sent=False,
        reminder_3d_sent=False,
    )
    session.add(sub)
    await session.flush()
    return sub


async def revoke_user_subscriptions(
    session: AsyncSession, user_id: int, notes: str | None = None
) -> int:
    now = utcnow()
    result = await session.execute(
        select(Subscription).where(
            Subscription.user_id == user_id,
            Subscription.status == "active",
        )
    )
    subs = list(result.scalars().all())
    for sub in subs:
        sub.status = "cancelled"
        sub.updated_at = now
        if notes:
            sub.notes = f"{sub.notes or ''} | Bekor qilindi: {notes}".strip(" |")
    await session.flush()
    return len(subs)


async def expire_overdue_subscriptions(session: AsyncSession) -> list[Subscription]:
    """Expire overdue active subscriptions and return those users whose premium actually ended."""
    now = utcnow()
    result = await session.execute(
        select(Subscription).where(
            Subscription.status == "active",
            Subscription.expires_at <= now,
        )
    )
    overdue = list(result.scalars().all())
    affected_user_ids: set[int] = set()
    for sub in overdue:
        sub.status = "expired"
        sub.updated_at = now
        affected_user_ids.add(sub.user_id)
    await session.flush()

    # Only return subscriptions for users who no longer have ANY other active sub
    truly_expired: list[Subscription] = []
    seen_users: set[int] = set()
    for sub in overdue:
        if sub.user_id in seen_users:
            continue
        seen_users.add(sub.user_id)
        still_active = await get_active_subscription(session, sub.user_id)
        if still_active is None:
            truly_expired.append(sub)
    return truly_expired


async def collect_due_reminders(
    session: AsyncSession,
) -> tuple[list[Subscription], list[Subscription]]:
    """Return (7-day reminders, 3-day reminders) based on each user's furthest expiry."""
    now = utcnow()
    in_3_days = now + timedelta(days=3)
    in_7_days = now + timedelta(days=7)

    result = await session.execute(
        select(Subscription)
        .where(
            Subscription.status == "active",
            Subscription.expires_at > now,
            Subscription.expires_at <= in_7_days,
        )
        .order_by(Subscription.user_id, Subscription.expires_at.desc())
    )
    all_candidates = list(result.scalars().all())

    # Pick only the furthest-expiring active subscription per user
    latest_by_user: dict[int, Subscription] = {}
    for sub in all_candidates:
        if sub.user_id not in latest_by_user:
            # Make sure user does not also have another active subscription beyond 7 days
            furthest = await get_active_subscription(session, sub.user_id)
            if furthest is not None:
                latest_by_user[sub.user_id] = furthest

    remind_7d: list[Subscription] = []
    remind_3d: list[Subscription] = []

    for sub in latest_by_user.values():
        exp = ensure_utc(sub.expires_at)
        if exp is None or exp <= now or exp > in_7_days:
            continue
        if exp <= in_3_days:
            if not sub.reminder_3d_sent:
                remind_3d.append(sub)
        else:
            if not sub.reminder_7d_sent:
                remind_7d.append(sub)

    return remind_7d, remind_3d
