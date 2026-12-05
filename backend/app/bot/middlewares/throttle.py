from __future__ import annotations

import time
from typing import Any, Awaitable, Callable, Dict

from aiogram import BaseMiddleware
from aiogram.types import CallbackQuery, Message, TelegramObject

from app.core.config import settings


class ThrottleMiddleware(BaseMiddleware):
    """Lightweight anti-spam throttling per Telegram user."""

    def __init__(self, rate_limit_seconds: float | None = None) -> None:
        self.rate_limit_seconds = (
            settings.BOT_THROTTLE_SECONDS
            if rate_limit_seconds is None
            else rate_limit_seconds
        )
        self._last_seen: dict[int, float] = {}

    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any],
    ) -> Any:
        if self.rate_limit_seconds <= 0:
            return await handler(event, data)

        tg_user = data.get("event_from_user")
        if tg_user is not None:
            now = time.monotonic()
            prev = self._last_seen.get(tg_user.id, 0.0)
            if now - prev < self.rate_limit_seconds:
                if isinstance(event, CallbackQuery):
                    await event.answer("⏳ Biroz kuting...", show_alert=False)
                return None
            self._last_seen[tg_user.id] = now

        return await handler(event, data)
