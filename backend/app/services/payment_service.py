from __future__ import annotations

import base64
import hashlib
import hmac
import json
import uuid
from typing import Any, Optional
from urllib.parse import urlencode

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.billing import Payment, Subscription
from app.models.user import User
from app.services.subscription_service import (
    activate_or_extend_subscription,
    revoke_user_subscriptions,
)
from app.services.utils import ensure_utc, utcnow


def build_click_checkout_url(payment: Payment) -> Optional[str]:
    if not settings.is_click_configured:
        return None
    params = {
        "service_id": settings.CLICK_SERVICE_ID,
        "merchant_id": settings.CLICK_MERCHANT_ID,
        "amount": str(payment.amount_uzs),
        "transaction_param": payment.merchant_trans_id,
    }
    if settings.CLICK_MERCHANT_USER_ID:
        params["merchant_user_id"] = settings.CLICK_MERCHANT_USER_ID
    return f"https://my.click.uz/services/pay?{urlencode(params)}"


def build_payme_checkout_url(payment: Payment) -> Optional[str]:
    if not settings.is_payme_configured:
        return None
    amount_tiyin = payment.amount_uzs * 100
    payload = f"m={settings.PAYME_MERCHANT_ID};ac.order_id={payment.merchant_trans_id};a={amount_tiyin}"
    encoded = base64.b64encode(payload.encode("utf-8")).decode("ascii")
    base_url = "https://test.paycom.uz" if settings.PAYME_TEST_MODE else "https://checkout.paycom.uz"
    return f"{base_url}/{encoded}"


async def create_payment_intent(
    session: AsyncSession,
    user: User,
    provider: str,
) -> dict[str, Any]:
    if provider not in ("click", "payme", "demo"):
        raise ValueError("Noto'g'ri to'lov tizimi tanlandi.")

    if provider == "demo" and not settings.PAYMENT_DEMO_MODE:
        raise ValueError("Demo to'lov rejimi hozirda o'chirilgan.")

    is_demo = provider == "demo"
    merchant_trans_id = f"EDU-{user.id}-{uuid.uuid4().hex[:10].upper()}"
    payment = Payment(
        user_id=user.id,
        provider=provider,
        amount_uzs=settings.PREMIUM_PRICE_UZS,
        status="pending",
        is_demo=is_demo,
        merchant_trans_id=merchant_trans_id,
    )
    session.add(payment)
    await session.flush()

    checkout_url: Optional[str] = None
    is_configured = True
    if provider == "click":
        checkout_url = build_click_checkout_url(payment)
        is_configured = settings.is_click_configured
    elif provider == "payme":
        checkout_url = build_payme_checkout_url(payment)
        is_configured = settings.is_payme_configured

    return {
        "payment": payment,
        "checkout_url": checkout_url,
        "is_configured": is_configured,
    }


async def get_payment_by_id(session: AsyncSession, payment_id: int) -> Optional[Payment]:
    res = await session.execute(select(Payment).where(Payment.id == payment_id))
    return res.scalar_one_or_none()


async def get_payment_by_merchant_id(
    session: AsyncSession, merchant_trans_id: str
) -> Optional[Payment]:
    res = await session.execute(
        select(Payment).where(Payment.merchant_trans_id == merchant_trans_id)
    )
    return res.scalar_one_or_none()


async def confirm_demo_payment(
    session: AsyncSession, payment_id: int, user_id: int
) -> tuple[bool, str, Optional[Subscription]]:
    if not settings.PAYMENT_DEMO_MODE:
        return False, "Demo to'lov rejimi o'chirilgan.", None

    payment = await get_payment_by_id(session, payment_id)
    if payment is None or payment.user_id != user_id:
        return False, "To'lov topilmadi.", None
    if not payment.is_demo or payment.provider != "demo":
        return False, "Bu tranzaksiya demo rejimiga tegishli emas.", None
    if payment.status == "paid":
        return False, "Bu demo to'lov allaqachon tasdiqlangan.", None
    if payment.status == "cancelled":
        return False, "Bekor qilingan to'lovni tasdiqlab bo'lmaydi.", None

    now = utcnow()
    payment.status = "paid"
    payment.paid_at = now
    payment.provider_trans_id = f"DEMO-{payment.id}"
    payment.raw_payload = {"mode": "demo", "confirmed_at": now.isoformat()}
    await session.flush()

    sub = await activate_or_extend_subscription(
        session,
        user_id=payment.user_id,
        days=settings.PREMIUM_DURATION_DAYS,
        source="demo",
        payment_id=payment.id,
        plan_name=f"Demo Premium ({settings.PREMIUM_DURATION_DAYS} kun)",
        notes="Sinov (Demo) to'lovi orqali faollashtirildi",
    )
    return True, "Demo to'lov muvaffaqiyatli tasdiqlandi!", sub


async def cancel_payment(
    session: AsyncSession, payment_id: int, user_id: int
) -> tuple[bool, str]:
    payment = await get_payment_by_id(session, payment_id)
    if payment is None or payment.user_id != user_id:
        return False, "To'lov topilmadi."
    if payment.status == "paid":
        return False, "Tasdiqlangan to'lovni bekor qilib bo'lmaydi."
    payment.status = "cancelled"
    payment.cancelled_at = utcnow()
    await session.flush()
    return True, "To'lov bekor qilindi. Premium faollashtirilmadi."


# ============================================================
# CLICK MERCHANT API WEBHOOK HANDLER
# ============================================================

def verify_click_signature(
    click_trans_id: str,
    service_id: str,
    merchant_trans_id: str,
    amount: str,
    action: str,
    sign_time: str,
    sign_string: str,
    merchant_prepare_id: str = "",
) -> bool:
    if not settings.CLICK_SECRET_KEY:
        return False
    raw = (
        f"{click_trans_id}{service_id}{settings.CLICK_SECRET_KEY}"
        f"{merchant_trans_id}{merchant_prepare_id if action == '1' else ''}"
        f"{amount}{action}{sign_time}"
    )
    expected = hashlib.md5(raw.encode("utf-8")).hexdigest().lower()
    return hmac.compare_digest(expected, (sign_string or "").lower())


async def handle_click_callback(
    session: AsyncSession, payload: dict[str, Any]
) -> tuple[dict[str, Any], Optional[User], Optional[Subscription]]:
    click_trans_id = str(payload.get("click_trans_id", ""))
    service_id = str(payload.get("service_id", ""))
    merchant_trans_id = str(payload.get("merchant_trans_id", ""))
    merchant_prepare_id = str(payload.get("merchant_prepare_id", "") or "")
    amount_raw = str(payload.get("amount", "0"))
    action = str(payload.get("action", ""))
    error_code = int(payload.get("error", 0) or 0)
    sign_time = str(payload.get("sign_time", ""))
    sign_string = str(payload.get("sign_string", ""))

    base_resp = {
        "click_trans_id": click_trans_id,
        "merchant_trans_id": merchant_trans_id,
    }

    if not settings.is_click_configured:
        return {**base_resp, "error": -8, "error_note": "Click is not configured"}, None, None

    if service_id != settings.CLICK_SERVICE_ID:
        return {**base_resp, "error": -8, "error_note": "Invalid service_id"}, None, None

    if not verify_click_signature(
        click_trans_id=click_trans_id,
        service_id=service_id,
        merchant_trans_id=merchant_trans_id,
        amount=amount_raw,
        action=action,
        sign_time=sign_time,
        sign_string=sign_string,
        merchant_prepare_id=merchant_prepare_id,
    ):
        return {**base_resp, "error": -1, "error_note": "SIGN CHECK FAILED!"}, None, None

    payment = await get_payment_by_merchant_id(session, merchant_trans_id)
    if payment is None or payment.is_demo or payment.provider != "click":
        return {**base_resp, "error": -5, "error_note": "Order does not exist"}, None, None

    try:
        paid_amount = int(round(float(amount_raw)))
    except ValueError:
        return {**base_resp, "error": -2, "error_note": "Incorrect parameter amount"}, None, None

    if paid_amount != payment.amount_uzs:
        return {**base_resp, "error": -2, "error_note": "Incorrect parameter amount"}, None, None

    if payment.status == "paid":
        return {**base_resp, "error": -4, "error_note": "Already paid"}, None, None

    if payment.status == "cancelled":
        return {**base_resp, "error": -9, "error_note": "Transaction cancelled"}, None, None

    if error_code < 0:
        payment.status = "cancelled"
        payment.cancelled_at = utcnow()
        payment.raw_payload = payload
        await session.flush()
        return {**base_resp, "error": -9, "error_note": "Transaction cancelled"}, None, None

    if action == "0":
        # Prepare step
        if payment.status == "pending":
            payment.status = "processing"
        payment.provider_trans_id = click_trans_id
        payment.provider_prepare_id = str(payment.id)
        payment.raw_payload = payload
        await session.flush()
        return (
            {
                **base_resp,
                "merchant_prepare_id": payment.id,
                "error": 0,
                "error_note": "Success",
            },
            None,
            None,
        )

    if action == "1":
        # Complete step
        if merchant_prepare_id and merchant_prepare_id != str(payment.id):
            return {**base_resp, "error": -6, "error_note": "Transaction does not exist"}, None, None

        now = utcnow()
        payment.status = "paid"
        payment.provider_trans_id = click_trans_id
        payment.paid_at = now
        payment.raw_payload = payload
        await session.flush()

        sub = await activate_or_extend_subscription(
            session,
            user_id=payment.user_id,
            days=settings.PREMIUM_DURATION_DAYS,
            source="paid",
            payment_id=payment.id,
            plan_name=f"Premium {settings.PREMIUM_DURATION_DAYS} kun (Click)",
            notes=f"Click #{click_trans_id}",
        )
        return (
            {
                **base_resp,
                "merchant_confirm_id": payment.id,
                "error": 0,
                "error_note": "Success",
            },
            payment.user,
            sub,
        )

    return {**base_resp, "error": -3, "error_note": "Action not found"}, None, None


# ============================================================
# PAYME JSON-RPC MERCHANT API HANDLER
# ============================================================

def _payme_error(req_id: Any, code: int, message_uz: str, data: str | None = None) -> dict[str, Any]:
    err: dict[str, Any] = {
        "code": code,
        "message": {
            "uz": message_uz,
            "ru": message_uz,
            "en": message_uz,
        },
    }
    if data:
        err["data"] = data
    return {"id": req_id, "error": err}


def verify_payme_basic_auth(auth_header: Optional[str]) -> bool:
    if not settings.is_payme_configured:
        return False
    if not auth_header or not auth_header.startswith("Basic "):
        return False
    try:
        encoded = auth_header.split(" ", 1)[1].strip()
        decoded = base64.b64decode(encoded).decode("utf-8")
        username, password = decoded.split(":", 1)
    except Exception:
        return False
    return username == "Paycom" and hmac.compare_digest(password, settings.PAYME_SECRET_KEY)


async def handle_payme_rpc(
    session: AsyncSession, body: dict[str, Any], auth_header: Optional[str]
) -> tuple[dict[str, Any], Optional[User], Optional[Subscription]]:
    req_id = body.get("id")
    if not verify_payme_basic_auth(auth_header):
        return _payme_error(req_id, -32504, "Avtorizatsiya xatosi"), None, None

    method = body.get("method")
    params = body.get("params") or {}

    if method == "CheckPerformTransaction":
        order_id = str((params.get("account") or {}).get("order_id", ""))
        amount_tiyin = int(params.get("amount", 0) or 0)
        payment = await get_payment_by_merchant_id(session, order_id)
        if payment is None or payment.is_demo or payment.provider != "payme":
            return _payme_error(req_id, -31050, "Buyurtma topilmadi", "order_id"), None, None
        if payment.status in ("paid", "cancelled"):
            return _payme_error(req_id, -31051, "Buyurtma allaqachon yakunlangan", "order_id"), None, None
        if amount_tiyin != payment.amount_uzs * 100:
            return _payme_error(req_id, -31001, "Noto'g'ri summa", "amount"), None, None
        return {"id": req_id, "result": {"allow": True}}, None, None

    if method == "CreateTransaction":
        payme_id = str(params.get("id", ""))
        time_ms = int(params.get("time", 0) or 0)
        amount_tiyin = int(params.get("amount", 0) or 0)
        order_id = str((params.get("account") or {}).get("order_id", ""))

        # Idempotent check by Payme trans id
        existing_by_trans = (
            await session.execute(
                select(Payment).where(
                    Payment.provider == "payme",
                    Payment.provider_trans_id == payme_id,
                )
            )
        ).scalar_one_or_none()
        if existing_by_trans is not None:
            if existing_by_trans.status == "cancelled":
                return _payme_error(req_id, -31008, "Tranzaksiya bekor qilingan"), None, None
            state = 2 if existing_by_trans.status == "paid" else 1
            return (
                {
                    "id": req_id,
                    "result": {
                        "create_time": existing_by_trans.provider_time_ms or time_ms,
                        "transaction": str(existing_by_trans.id),
                        "state": state,
                    },
                },
                None,
                None,
            )

        payment = await get_payment_by_merchant_id(session, order_id)
        if payment is None or payment.is_demo or payment.provider != "payme":
            return _payme_error(req_id, -31050, "Buyurtma topilmadi", "order_id"), None, None
        if amount_tiyin != payment.amount_uzs * 100:
            return _payme_error(req_id, -31001, "Noto'g'ri summa", "amount"), None, None
        if payment.provider_trans_id and payment.provider_trans_id != payme_id:
            return _payme_error(req_id, -31052, "Buyurtma boshqa tranzaksiya bilan band", "order_id"), None, None
        if payment.status != "pending":
            return _payme_error(req_id, -31008, "Tranzaksiya holati mos emas"), None, None

        payment.provider_trans_id = payme_id
        payment.provider_time_ms = time_ms
        payment.status = "processing"
        payment.raw_payload = params
        await session.flush()

        return (
            {
                "id": req_id,
                "result": {
                    "create_time": time_ms,
                    "transaction": str(payment.id),
                    "state": 1,
                },
            },
            None,
            None,
        )

    if method == "PerformTransaction":
        payme_id = str(params.get("id", ""))
        payment = (
            await session.execute(
                select(Payment).where(
                    Payment.provider == "payme",
                    Payment.provider_trans_id == payme_id,
                )
            )
        ).scalar_one_or_none()
        if payment is None:
            return _payme_error(req_id, -31003, "Tranzaksiya topilmadi"), None, None
        if payment.status == "cancelled":
            return _payme_error(req_id, -31008, "Tranzaksiya bekor qilingan"), None, None
        if payment.status == "paid":
            paid_ms = int((ensure_utc(payment.paid_at) or utcnow()).timestamp() * 1000)
            return (
                {
                    "id": req_id,
                    "result": {
                        "transaction": str(payment.id),
                        "perform_time": paid_ms,
                        "state": 2,
                    },
                },
                None,
                None,
            )

        now = utcnow()
        payment.status = "paid"
        payment.paid_at = now
        await session.flush()

        sub = await activate_or_extend_subscription(
            session,
            user_id=payment.user_id,
            days=settings.PREMIUM_DURATION_DAYS,
            source="paid",
            payment_id=payment.id,
            plan_name=f"Premium {settings.PREMIUM_DURATION_DAYS} kun (Payme)",
            notes=f"Payme #{payme_id}",
        )
        paid_ms = int(now.timestamp() * 1000)
        return (
            {
                "id": req_id,
                "result": {
                    "transaction": str(payment.id),
                    "perform_time": paid_ms,
                    "state": 2,
                },
            },
            payment.user,
            sub,
        )

    if method == "CancelTransaction":
        payme_id = str(params.get("id", ""))
        reason = int(params.get("reason", 0) or 0)
        payment = (
            await session.execute(
                select(Payment).where(
                    Payment.provider == "payme",
                    Payment.provider_trans_id == payme_id,
                )
            )
        ).scalar_one_or_none()
        if payment is None:
            return _payme_error(req_id, -31003, "Tranzaksiya topilmadi"), None, None

        if payment.status == "cancelled":
            cancel_ms = int((ensure_utc(payment.cancelled_at) or utcnow()).timestamp() * 1000)
            state = -2 if payment.paid_at is not None else -1
            return (
                {
                    "id": req_id,
                    "result": {
                        "transaction": str(payment.id),
                        "cancel_time": cancel_ms,
                        "state": state,
                    },
                },
                None,
                None,
            )

        now = utcnow()
        was_paid = payment.status == "paid"
        payment.status = "cancelled"
        payment.cancelled_at = now
        payment.cancel_reason = reason

        if was_paid:
            sub_res = await session.execute(
                select(Subscription).where(Subscription.payment_id == payment.id)
            )
            linked_sub = sub_res.scalar_one_or_none()
            if linked_sub is not None:
                linked_sub.status = "cancelled"
                linked_sub.notes = f"{linked_sub.notes or ''} | Payme bekor qilindi (reason={reason})".strip(" |")
            else:
                await revoke_user_subscriptions(session, payment.user_id, notes="Payme cancel")

        await session.flush()
        cancel_ms = int(now.timestamp() * 1000)
        return (
            {
                "id": req_id,
                "result": {
                    "transaction": str(payment.id),
                    "cancel_time": cancel_ms,
                    "state": -2 if was_paid else -1,
                },
            },
            None,
            None,
        )

    if method == "CheckTransaction":
        payme_id = str(params.get("id", ""))
        payment = (
            await session.execute(
                select(Payment).where(
                    Payment.provider == "payme",
                    Payment.provider_trans_id == payme_id,
                )
            )
        ).scalar_one_or_none()
        if payment is None:
            return _payme_error(req_id, -31003, "Tranzaksiya topilmadi"), None, None

        create_ms = payment.provider_time_ms or int(
            (ensure_utc(payment.created_at) or utcnow()).timestamp() * 1000
        )
        perform_ms = int(ensure_utc(payment.paid_at).timestamp() * 1000) if payment.paid_at else 0
        cancel_ms = (
            int(ensure_utc(payment.cancelled_at).timestamp() * 1000)
            if payment.cancelled_at
            else 0
        )
        if payment.status == "paid":
            state = 2
        elif payment.status == "cancelled":
            state = -2 if payment.paid_at else -1
        else:
            state = 1

        return (
            {
                "id": req_id,
                "result": {
                    "create_time": create_ms,
                    "perform_time": perform_ms,
                    "cancel_time": cancel_ms,
                    "transaction": str(payment.id),
                    "state": state,
                    "reason": payment.cancel_reason,
                },
            },
            None,
            None,
        )

    if method == "GetStatement":
        from_ms = int(params.get("from", 0) or 0)
        to_ms = int(params.get("to", 0) or 0)
        stmt = select(Payment).where(
            Payment.provider == "payme",
            Payment.provider_trans_id.is_not(None),
        )
        if from_ms:
            stmt = stmt.where(Payment.provider_time_ms >= from_ms)
        if to_ms:
            stmt = stmt.where(Payment.provider_time_ms <= to_ms)
        payments = list((await session.execute(stmt)).scalars().all())
        txs = []
        for p in payments:
            state = 2 if p.status == "paid" else (-2 if p.status == "cancelled" and p.paid_at else (-1 if p.status == "cancelled" else 1))
            txs.append(
                {
                    "id": p.provider_trans_id,
                    "time": p.provider_time_ms or 0,
                    "amount": p.amount_uzs * 100,
                    "account": {"order_id": p.merchant_trans_id},
                    "create_time": p.provider_time_ms or 0,
                    "perform_time": int(ensure_utc(p.paid_at).timestamp() * 1000) if p.paid_at else 0,
                    "cancel_time": int(ensure_utc(p.cancelled_at).timestamp() * 1000) if p.cancelled_at else 0,
                    "transaction": str(p.id),
                    "state": state,
                    "reason": p.cancel_reason,
                }
            )
        return {"id": req_id, "result": {"transactions": txs}}, None, None

    return _payme_error(req_id, -32601, "Metod topilmadi"), None, None
