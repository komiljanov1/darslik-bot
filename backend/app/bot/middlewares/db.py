from __future__ import annotations

from typing import Any, Awaitable, Callable, Dict

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message, TelegramObject

from app.core.database import async_session_factory
from app.services.user_service import get_or_create_user


class DbSessionMiddleware(BaseMiddleware):
    """Provides an AsyncSession and upserts the Telegram user per update."""

    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        tg_user = data.get("event_from_user")
        async with async_session_factory() as session:
            data["session"] = session
            if tg_user is not None and not tg_user.is_bot:
                full_name = " ".join(
                    p for p in [tg_user.first_name, tg_user.last_name] if p
                ).strip() or tg_user.username or "Foydalanuvchi"
                db_user, is_new = await get_or_create_user(
                    session=session,
                    telegram_id=tg_user.id,
                    full_name=full_name,
                    username=tg_user.username,
                )
                data["db_user"] = db_user
                data["is_new_user"] = is_new

                if db_user.is_blocked:
                    await session.commit()
                    if isinstance(event, Message):
                        await event.answer(
                            "⛔ Sizning akkauntingiz administrator tomonidan bloklangan."
                        )
                    elif isinstance(event, CallbackQuery):
                        await event.answer(
                            "⛔ Akkauntingiz bloklangan.", show_alert=True
                        )
                    return None

            try:
                result = await handler(event, data)
                await session.commit()
                return result
            except Exception:
                await session.rollback()
                raise
