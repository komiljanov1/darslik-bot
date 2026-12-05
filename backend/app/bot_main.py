from __future__ import annotations

import asyncio
import contextlib
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage

from app.bot.handlers import (
    admin_upload,
    free_course,
    premium,
    profile,
    progress,
    referral,
    start,
    subjects,
    tests,
)
from app.bot.middlewares.db import DbSessionMiddleware
from app.bot.middlewares.throttle import ThrottleMiddleware
from app.bot.scheduler import start_scheduler_loop
from app.core.config import settings
from app.core.database import async_session_factory
from app.core.logging import setup_logging
from app.seed import seed_database

logger = logging.getLogger(__name__)


def build_dispatcher() -> Dispatcher:
    dp = Dispatcher(storage=MemoryStorage())

    dp.update.middleware(ThrottleMiddleware())
    dp.update.middleware(DbSessionMiddleware())

    # Order matters: admin_upload & start should catch commands/FSM first
    dp.include_router(start.router)
    dp.include_router(admin_upload.router)
    dp.include_router(free_course.router)
    dp.include_router(subjects.router)
    dp.include_router(premium.router)
    dp.include_router(progress.router)
    dp.include_router(tests.router)
    dp.include_router(referral.router)
    dp.include_router(profile.router)
    return dp


async def main() -> None:
    setup_logging()
    if not settings.BOT_TOKEN or "YOUR_TELEGRAM_BOT_TOKEN" in settings.BOT_TOKEN:
        logger.error(
            "BOT_TOKEN .env faylda sozlanmagan! Iltimos, BotFather dan token olib .env ga kiriting."
        )
        return

    async with async_session_factory() as session:
        await seed_database(session)

    bot = Bot(
        token=settings.BOT_TOKEN,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = build_dispatcher()
    scheduler_task = asyncio.create_task(start_scheduler_loop(bot, interval_seconds=300))

    logger.info("Telegram bot polling rejimida ishga tushmoqda...")
    try:
        await dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
    finally:
        scheduler_task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await scheduler_task
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
