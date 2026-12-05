from __future__ import annotations

import asyncio
import logging
from typing import Optional

from aiogram import Bot
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.admin import Notification
from app.models.billing import Subscription
from app.models.user import User
from app.services.utils import utcnow

logger = logging.getLogger(__name__)


async def send_telegram_message_safe(
    telegram_id: int,
    text: str,
    bot: Optional[Bot] = None,
) -> bool:
    """Send a Telegram message via supplied Bot instance or temporary Bot client."""
    if not settings.BOT_TOKEN or "YOUR_TELEGRAM_BOT_TOKEN" in settings.BOT_TOKEN:
        logger.debug("BOT_TOKEN sozlanmagan, xabar yuborish o'tkazib yuborildi.")
        return False

    own_bot = bot is None
    client = bot or Bot(token=settings.BOT_TOKEN)
    try:
        await client.send_message(chat_id=telegram_id, text=text, parse_mode="HTML")
        return True
    except Exception as exc:
        logger.warning("Telegram xabar yuborishda xato (%s): %s", telegram_id, exc)
        return False
    finally:
        if own_bot:
            await client.session.close()


async def resolve_audience_telegram_ids(
    session: AsyncSession, notification: Notification
) -> list[int]:
    now = utcnow()
    if notification.target_audience == "single" and notification.target_user_id:
        res = await session.execute(
            select(User.telegram_id).where(
                User.id == notification.target_user_id, User.is_blocked.is_(False)
            )
        )
        return list(res.scalars().all())

    if notification.target_audience == "premium":
        res = await session.execute(
            select(User.telegram_id)
            .join(Subscription, Subscription.user_id == User.id)
            .where(
                User.is_blocked.is_(False),
                Subscription.status == "active",
                Subscription.expires_at > now,
            )
            .distinct()
        )
        return list(res.scalars().all())

    if notification.target_audience == "free":
        active_premium_subq = (
            select(Subscription.user_id)
            .where(Subscription.status == "active", Subscription.expires_at > now)
            .distinct()
        )
        res = await session.execute(
            select(User.telegram_id).where(
                User.is_blocked.is_(False),
                User.id.notin_(active_premium_subq),
            )
        )
        return list(res.scalars().all())

    # Default: all non-blocked users
    res = await session.execute(
        select(User.telegram_id).where(User.is_blocked.is_(False))
    )
    return list(res.scalars().all())


async def dispatch_notification(
    session: AsyncSession,
    notification: Notification,
    bot: Optional[Bot] = None,
) -> Notification:
    recipients = await resolve_audience_telegram_ids(session, notification)
    notification.total_recipients = len(recipients)
    notification.status = "sending"
    await session.flush()

    if not settings.BOT_TOKEN or "YOUR_TELEGRAM_BOT_TOKEN" in settings.BOT_TOKEN:
        # Store queued notification cleanly when bot token is not yet configured
        notification.status = "pending"
        await session.flush()
        return notification

    own_bot = bot is None
    client = bot or Bot(token=settings.BOT_TOKEN)
    sent = 0
    failed = 0
    header_icon = {
        "new_course": "🆕",
        "reminder": "⏰",
        "system": "⚙️",
        "announcement": "📢",
    }.get(notification.notification_type, "📢")
    full_text = f"{header_icon} <b>{notification.title}</b>\n\n{notification.message}"

    try:
        for chat_id in recipients:
            ok = await send_telegram_message_safe(chat_id, full_text, bot=client)
            if ok:
                sent += 1
            else:
                failed += 1
            await asyncio.sleep(0.04)  # Stay safely under Telegram 30 msg/sec broadcast limit
        notification.sent_count = sent
        notification.failed_count = failed
        notification.status = "sent" if sent > 0 or len(recipients) == 0 else "failed"
        notification.sent_at = utcnow()
    finally:
        if own_bot:
            await client.session.close()

    await session.flush()
    return notification
