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


async def _ensure_webhook_with_retry(
    application: FastAPI, bot: Bot, webhook_url: str, allowed_updates: list[str]
) -> None:
    delays = [0, 3, 6, 12, 20]
    for attempt, delay in enumerate(delays, start=1):
        if delay:
            await asyncio.sleep(delay)
        try:
            await bot.set_webhook(
                url=webhook_url,
                secret_token=settings.effective_webhook_secret or None,
                allowed_updates=allowed_updates,
            )
            application.state.webhook_registered = True
            application.state.webhook_error = None
            logger.info("Telegram bot webhook ulandi (urinish %s): %s", attempt, webhook_url)
            return
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            application.state.webhook_registered = False
            application.state.webhook_error = type(exc).__name__
            logger.warning(
                "Webhook ulashda xato (urinish %s/%s): %s", attempt, len(delays), exc
            )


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
    webhook_task: asyncio.Task | None = None

    token = settings.clean_bot_token
    has_valid_token = bool(token) and "YOUR_TELEGRAM_BOT_TOKEN" not in token
    application.state.bot_configured = has_valid_token
    application.state.bot_mode = "disabled"
    application.state.webhook_registered = False
    application.state.webhook_error = None

    if has_valid_token and (settings.RUN_BOT_IN_API or settings.effective_webhook_url):
        bot = Bot(
            token=token,
            default=DefaultBotProperties(parse_mode=ParseMode.HTML),
        )
        dp = build_dispatcher()
        application.state.bot = bot
        application.state.dp = dp

        scheduler_task = asyncio.create_task(start_scheduler_loop(bot, interval_seconds=300))
        if settings.effective_webhook_url:
            application.state.bot_mode = "webhook"
            webhook_url = settings.effective_webhook_url + "/api/v1/webhooks/telegram"
            webhook_task = asyncio.create_task(
                _ensure_webhook_with_retry(
                    application, bot, webhook_url, dp.resolve_used_update_types()
                )
            )
        else:
            application.state.bot_mode = "polling"
            await bot.delete_webhook(drop_pending_updates=False)
            polling_task = asyncio.create_task(
                dp.start_polling(
                    bot,
                    handle_signals=False,
                    allowed_updates=dp.resolve_used_update_types(),
                )
            )
            logger.info("Telegram bot API ichida polling rejimida ishga tushdi.")

    yield

    for task in (webhook_task, polling_task, scheduler_task):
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
async def health_check(request: Request) -> dict:
    return {
        "status": "ok",
        "app": settings.APP_NAME,
        "environment": settings.ENVIRONMENT,
        "bot_configured": getattr(request.app.state, "bot_configured", False),
        "bot_mode": getattr(request.app.state, "bot_mode", "disabled"),
        "webhook_url_set": bool(settings.effective_webhook_url),
        "webhook_registered": getattr(request.app.state, "webhook_registered", False),
        "webhook_error": getattr(request.app.state, "webhook_error", None),
    }


app.include_router(api_router)
