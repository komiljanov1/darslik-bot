from __future__ import annotations

import hmac
from typing import Any

from aiogram.types import Update
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.services.notification_service import send_telegram_message_safe
from app.services.payment_service import handle_click_callback, handle_payme_rpc
from app.services.utils import format_dt_uz

router = APIRouter(prefix="/webhooks", tags=["To‘lov va Bot Webhooklari"])


async def _extract_click_payload(request: Request) -> dict[str, Any]:
    content_type = request.headers.get("content-type", "")
    if "application/json" in content_type:
        return dict(await request.json())
    form = await request.form()
    return dict(form)


async def _notify_payment_success(telegram_id: int, expires_at: Any, provider: str) -> None:
    await send_telegram_message_safe(
        telegram_id,
        f"🎉 <b>To‘lov muvaffaqiyatli tasdiqlandi ({provider})!</b>\n\n"
        "⭐ Sizning <b>365 kunlik Premium obunangiz</b> faollashtirildi.\n"
        f"📅 Tugash sanasi: <b>{format_dt_uz(expires_at)}</b>\n\n"
        "Endi barcha 12+ fanlar, video darsliklar va testlar siz uchun ochiq! 📚",
    )


@router.post("/click/prepare")
@router.post("/click/complete")
@router.post("/click")
async def click_webhook(
    request: Request,
    session: AsyncSession = Depends(get_db),
) -> JSONResponse:
    payload = await _extract_click_payload(request)
    resp, activated_user, sub = await handle_click_callback(session, payload)
    await session.commit()

    if activated_user is not None and sub is not None:
        await _notify_payment_success(activated_user.telegram_id, sub.expires_at, "Click")

    return JSONResponse(content=resp)


@router.post("/payme")
async def payme_webhook(
    request: Request,
    session: AsyncSession = Depends(get_db),
) -> JSONResponse:
    try:
        body = await request.json()
    except Exception:
        return JSONResponse(
            content={"id": None, "error": {"code": -32700, "message": "Parse error"}}
        )

    auth_header = request.headers.get("Authorization")
    resp, activated_user, sub = await handle_payme_rpc(session, body, auth_header)
    await session.commit()

    if activated_user is not None and sub is not None:
        await _notify_payment_success(activated_user.telegram_id, sub.expires_at, "Payme")

    return JSONResponse(content=resp)


@router.post("/telegram")
async def telegram_webhook(request: Request) -> dict[str, bool]:
    expected_secret = settings.effective_webhook_secret
    if expected_secret:
        header_secret = request.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
        if not hmac.compare_digest(header_secret, expected_secret):
            raise HTTPException(status_code=403, detail="Noto‘g‘ri webhook tokeni.")

    bot = getattr(request.app.state, "bot", None)
    dp = getattr(request.app.state, "dp", None)
    if bot is None or dp is None:
        raise HTTPException(status_code=503, detail="Bot webhook rejimi faol emas.")

    raw_update = await request.json()
    update = Update.model_validate(raw_update, context={"bot": bot})
    await dp.feed_update(bot, update)
    return {"ok": True}
