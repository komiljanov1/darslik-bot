from __future__ import annotations

import asyncio
import logging

from aiogram import Bot
from sqlalchemy import select

from app.core.database import async_session_factory
from app.models.admin import Notification
from app.models.user import User
from app.services.notification_service import (
    dispatch_notification,
    send_telegram_message_safe,
)
from app.services.subscription_service import (
    collect_due_reminders,
    expire_overdue_subscriptions,
)
from app.services.utils import format_dt_uz

logger = logging.getLogger(__name__)


async def run_maintenance_cycle(bot: Bot) -> None:
    """Expire overdue subscriptions, send 7d/3d reminders, and flush queued broadcasts."""
    async with async_session_factory() as session:
        # 1. Expire overdue subscriptions and notify users whose premium ended
        expired_subs = await expire_overdue_subscriptions(session)
        for sub in expired_subs:
            user = (
                await session.execute(select(User).where(User.id == sub.user_id))
            ).scalar_one_or_none()
            if user and not user.is_blocked:
                await send_telegram_message_safe(
                    user.telegram_id,
                    "⏰ <b>Premium obunangiz muddati tugadi.</b>\n\n"
                    "Premium darsliklar va testlardan cheklovsiz foydalanishda davom etish uchun "
                    "⭐ <b>Premium obuna</b> bo‘limidan obunangizni yangilang!",
                    bot=bot,
                )

        # 2. Send 7-day and 3-day expiration reminders
        remind_7d, remind_3d = await collect_due_reminders(session)
        for sub in remind_7d:
            user = (
                await session.execute(select(User).where(User.id == sub.user_id))
            ).scalar_one_or_none()
            if user and not user.is_blocked:
                sent = await send_telegram_message_safe(
                    user.telegram_id,
                    "⏳ <b>Obuna eslatmasi (7 kun qoldi)</b>\n\n"
                    f"Sizning ⭐ Premium obunangiz <b>{format_dt_uz(sub.expires_at)}</b> da tugaydi.\n"
                    "Uzluksiz o‘qish uchun obunangizni oldindan uzaytirishingiz mumkin!",
                    bot=bot,
                )
                if sent:
                    sub.reminder_7d_sent = True

        for sub in remind_3d:
            user = (
                await session.execute(select(User).where(User.id == sub.user_id))
            ).scalar_one_or_none()
            if user and not user.is_blocked:
                sent = await send_telegram_message_safe(
                    user.telegram_id,
                    "⚠️ <b>Muhim eslatma (3 kun qoldi)</b>\n\n"
                    f"Sizning ⭐ Premium obunangiz tugashiga 3 kundan kam vaqt qoldi (<b>{format_dt_uz(sub.expires_at)}</b>).\n"
                    "⭐ <b>Premium obuna</b> bo‘limi orqali obunangizni oson uzaytiring!",
                    bot=bot,
                )
                if sent:
                    sub.reminder_3d_sent = True

        # 3. Flush any pending notifications created while API ran without bot polling
        pending_notifs = list(
            (
                await session.execute(
                    select(Notification).where(Notification.status == "pending")
                )
            )
            .scalars()
            .all()
        )
        for notif in pending_notifs:
            await dispatch_notification(session, notif, bot=bot)

        await session.commit()


async def start_scheduler_loop(bot: Bot, interval_seconds: int = 300) -> None:
    logger.info("Fon rejalashtiruvchi (scheduler) ishga tushirildi.")
    while True:
        try:
            await run_maintenance_cycle(bot)
        except asyncio.CancelledError:
            logger.info("Scheduler to‘xtatildi.")
            raise
        except Exception as exc:
            logger.exception("Scheduler siklida xatolik: %s", exc)
        await asyncio.sleep(interval_seconds)
