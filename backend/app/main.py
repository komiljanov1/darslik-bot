from __future__ import annotations

import asyncio
import contextlib
import logging
from contextlib import asynccontextmanager

from aiogram import Bot
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import api_router
from app.bot.scheduler import start_scheduler_loop
from app.bot_main import build_dispatcher
from app.core.config import settings
from app.core.database import async_session_factory
from app.core.logging import setup_logging
from app.seed import seed_database

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(application: FastAPI):
    setup_logging()
    logger.info("FastAPI backend ishga tushmoqda...")
    try:
        async with async_session_factory() as session:
            await seed_database(session)
    except Exception as exc:
        logger.warning("Startup seed o'tkazib yuborildi yoki xato: %s", exc)

    bot: Bot | None = None
    polling_task: asyncio.Task | None = None
    scheduler_task: asyncio.Task | None = None

    has_valid_token = (
        bool(settings.BOT_TOKEN) and "YOUR_TELEGRAM_BOT_TOKEN" not in settings.BOT_TOKEN
    )
    if has_valid_token and (settings.RUN_BOT_IN_API or settings.effective_webhook_url):
        bot = Bot(
            token=settings.BOT_TOKEN,
            default=DefaultBotProperties(parse_mode=ParseMode.HTML),
        )
        dp = build_dispatcher()
        application.state.bot = bot
        application.state.dp = dp

        scheduler_task = asyncio.create_task(start_scheduler_loop(bot, interval_seconds=300))
        if settings.effective_webhook_url:
            webhook_url = settings.effective_webhook_url + "/api/v1/webhooks/telegram"
            try:
                await bot.set_webhook(
                    url=webhook_url,
                    secret_token=settings.BOT_WEBHOOK_SECRET or None,
                    allowed_updates=dp.resolve_used_update_types(),
                )
                logger.info("Telegram bot webhook ulandi: %s", webhook_url)
            except Exception as exc:
                logger.warning("Webhook ulashda xato (keyin qayta urinib ko'riladi): %s", exc)
        else:
            await bot.delete_webhook(drop_pending_updates=False)
            polling_task = asyncio.create_task(
                dp.start_polling(bot, allowed_updates=dp.resolve_used_update_types())
            )
            logger.info("Telegram bot API ichida polling rejimida ishga tushdi.")

    yield

    for task in (polling_task, scheduler_task):
        if task is not None:
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task
    if bot is not None:
        await bot.session.close()
    logger.info("FastAPI backend to'xtatildi.")


app = FastAPI(
    title=settings.APP_NAME,
    version="1.0.0",
    description="O'zbekiston bozori uchun Premium Telegram Ta'lim Platformasi API",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def global_exception_handler(_: Request, exc: Exception) -> JSONResponse:
    logger.exception("Kutilmagan server xatosi: %s", exc)
    return JSONResponse(
        status_code=500,
        content={"detail": "Ichki server xatoligi yuz berdi."},
    )


@app.get("/health", tags=["Health"])
async def health_check() -> dict:
    return {"status": "ok", "app": settings.APP_NAME, "environment": settings.ENVIRONMENT}


app.include_router(api_router)
