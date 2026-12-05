from __future__ import annotations

import base64
import hashlib
from datetime import timedelta

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.services.admin_service import get_dashboard_statistics
from app.services.payment_service import (
    cancel_payment,
    confirm_demo_payment,
    create_payment_intent,
    handle_click_callback,
    handle_payme_rpc,
)
from app.services.subscription_service import (
    activate_or_extend_subscription,
    collect_due_reminders,
    get_user_premium_summary,
)
from app.services.user_service import get_or_create_user
from app.services.utils import ensure_utc, utcnow


@pytest.mark.asyncio
async def test_demo_and_cancelled_payments_separation(
    db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "PAYMENT_DEMO_MODE", True)
    user, _ = await get_or_create_user(db_session, 3001, "Demo User")

    # Cancelled payment never unlocks premium
    intent_cancel = await create_payment_intent(db_session, user, "demo")
    ok_cancel, _ = await cancel_payment(db_session, intent_cancel["payment"].id, user.id)
    assert ok_cancel is True
    assert (await get_user_premium_summary(db_session, user.id))["is_premium"] is False

    # Confirmed demo payment activates demo sub, NEVER real revenue
    intent_ok = await create_payment_intent(db_session, user, "demo")
    ok_demo, _, sub = await confirm_demo_payment(
        db_session, intent_ok["payment"].id, user.id
    )
    assert ok_demo is True
    assert sub is not None and sub.source == "demo"
    await db_session.commit()

    dash = await get_dashboard_statistics(db_session)
    assert dash["total_real_revenue_uzs"] == 0
    assert dash["total_demo_revenue_uzs"] == settings.PREMIUM_PRICE_UZS
    assert dash["paid_premium_users"] == 0


@pytest.mark.asyncio
async def test_click_webhook_signature_idempotency_and_activation(
    db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "CLICK_MERCHANT_ID", "111")
    monkeypatch.setattr(settings, "CLICK_SERVICE_ID", "222")
    monkeypatch.setattr(settings, "CLICK_SECRET_KEY", "click_secret_test")

    user, _ = await get_or_create_user(db_session, 3002, "Click Buyer")
    intent = await create_payment_intent(db_session, user, "click")
    payment = intent["payment"]
    await db_session.commit()

    click_trans_id = "999001"
    amount = str(payment.amount_uzs)
    sign_time = "2026-12-04 19:00:00"

    # 1. Invalid signature rejected
    bad_resp, _, _ = await handle_click_callback(
        db_session,
        {
            "click_trans_id": click_trans_id,
            "service_id": "222",
            "merchant_trans_id": payment.merchant_trans_id,
            "amount": amount,
            "action": "0",
            "error": "0",
            "sign_time": sign_time,
            "sign_string": "invalid_sig",
        },
    )
    assert bad_resp["error"] == -1

    # 2. Valid Prepare (action=0)
    prep_raw = f"{click_trans_id}222click_secret_test{payment.merchant_trans_id}{amount}0{sign_time}"
    prep_sig = hashlib.md5(prep_raw.encode()).hexdigest()
    prep_resp, _, _ = await handle_click_callback(
        db_session,
        {
            "click_trans_id": click_trans_id,
            "service_id": "222",
            "merchant_trans_id": payment.merchant_trans_id,
            "amount": amount,
            "action": "0",
            "error": "0",
            "sign_time": sign_time,
            "sign_string": prep_sig,
        },
    )
    assert prep_resp["error"] == 0
    prepare_id = str(prep_resp["merchant_prepare_id"])

    # 3. Valid Complete (action=1)
    comp_raw = f"{click_trans_id}222click_secret_test{payment.merchant_trans_id}{prepare_id}{amount}1{sign_time}"
    comp_sig = hashlib.md5(comp_raw.encode()).hexdigest()
    comp_resp, act_user, sub = await handle_click_callback(
        db_session,
        {
            "click_trans_id": click_trans_id,
            "service_id": "222",
            "merchant_trans_id": payment.merchant_trans_id,
            "merchant_prepare_id": prepare_id,
            "amount": amount,
            "action": "1",
            "error": "0",
            "sign_time": sign_time,
            "sign_string": comp_sig,
        },
    )
    assert comp_resp["error"] == 0
    assert act_user is not None and sub is not None
    assert sub.source == "paid"
    await db_session.commit()

    # 4. Duplicate callback protection
    dup_resp, dup_user, dup_sub = await handle_click_callback(
        db_session,
        {
            "click_trans_id": click_trans_id,
            "service_id": "222",
            "merchant_trans_id": payment.merchant_trans_id,
            "merchant_prepare_id": prepare_id,
            "amount": amount,
            "action": "1",
            "error": "0",
            "sign_time": sign_time,
            "sign_string": comp_sig,
        },
    )
    assert dup_resp["error"] == -4
    assert dup_user is None and dup_sub is None

    dash = await get_dashboard_statistics(db_session)
    assert dash["total_real_revenue_uzs"] == settings.PREMIUM_PRICE_UZS
    assert dash["paid_premium_users"] == 1


@pytest.mark.asyncio
async def test_payme_json_rpc_lifecycle(
    db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "PAYME_MERCHANT_ID", "payme_m_1")
    monkeypatch.setattr(settings, "PAYME_SECRET_KEY", "payme_secret_1")

    user, _ = await get_or_create_user(db_session, 3003, "Payme Buyer")
    intent = await create_payment_intent(db_session, user, "payme")
    payment = intent["payment"]
    await db_session.commit()

    auth_ok = "Basic " + base64.b64encode(b"Paycom:payme_secret_1").decode()
    amount_tiyin = payment.amount_uzs * 100

    # Unauthorized check
    unauth, _, _ = await handle_payme_rpc(
        db_session, {"id": 1, "method": "CheckPerformTransaction", "params": {}}, "Basic bad"
    )
    assert unauth["error"]["code"] == -32504

    # CheckPerformTransaction
    chk, _, _ = await handle_payme_rpc(
        db_session,
        {
            "id": 2,
            "method": "CheckPerformTransaction",
            "params": {
                "amount": amount_tiyin,
                "account": {"order_id": payment.merchant_trans_id},
            },
        },
        auth_ok,
    )
    assert chk["result"]["allow"] is True

    # CreateTransaction
    cr, _, _ = await handle_payme_rpc(
        db_session,
        {
            "id": 3,
            "method": "CreateTransaction",
            "params": {
                "id": "payme_tx_123",
                "time": 1700000000000,
                "amount": amount_tiyin,
                "account": {"order_id": payment.merchant_trans_id},
            },
        },
        auth_ok,
    )
    assert cr["result"]["state"] == 1

    # PerformTransaction
    pf, act_u, sub = await handle_payme_rpc(
        db_session,
        {"id": 4, "method": "PerformTransaction", "params": {"id": "payme_tx_123"}},
        auth_ok,
    )
    assert pf["result"]["state"] == 2
    assert act_u is not None and sub is not None
    assert (await get_user_premium_summary(db_session, user.id))["is_premium"] is True

    # CancelTransaction (refund revokes subscription!)
    cn, _, _ = await handle_payme_rpc(
        db_session,
        {"id": 5, "method": "CancelTransaction", "params": {"id": "payme_tx_123", "reason": 5}},
        auth_ok,
    )
    assert cn["result"]["state"] == -2
    assert (await get_user_premium_summary(db_session, user.id))["is_premium"] is False


@pytest.mark.asyncio
async def test_subscription_extension_and_reminders(db_session: AsyncSession) -> None:
    u_ext, _ = await get_or_create_user(db_session, 4000, "User Extended")
    u7, _ = await get_or_create_user(db_session, 4001, "User 7d")
    u3, _ = await get_or_create_user(db_session, 4002, "User 3d")

    sub1 = await activate_or_extend_subscription(db_session, u_ext.id, days=365, source="paid")
    sub2 = await activate_or_extend_subscription(db_session, u_ext.id, days=365, source="paid")
    assert (ensure_utc(sub2.expires_at) - ensure_utc(sub1.expires_at)).days == 365

    # User with 5 days left triggers 7-day reminder; user with 2 days left triggers 3-day reminder
    sub_5d = await activate_or_extend_subscription(db_session, u7.id, days=5, source="paid")
    sub_2d = await activate_or_extend_subscription(db_session, u3.id, days=2, source="paid")
    await db_session.flush()

    r7, r3 = await collect_due_reminders(db_session)
    assert any(s.id == sub_5d.id for s in r7)
    assert any(s.id == sub_2d.id for s in r3)
    assert not any(s.id == sub2.id for s in r7)

    # Idempotency once marked sent
    sub_5d.reminder_7d_sent = True
    sub_2d.reminder_3d_sent = True
    await db_session.flush()
    r7_again, r3_again = await collect_due_reminders(db_session)
    assert not any(s.id == sub_5d.id for s in r7_again)
    assert not any(s.id == sub_2d.id for s in r3_again)
