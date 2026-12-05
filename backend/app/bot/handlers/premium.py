from __future__ import annotations

from aiogram import F, Router
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot.keyboards.inline import (
    MenuCb,
    PayCb,
    payment_checkout_keyboard,
    payment_methods_keyboard,
    premium_overview_keyboard,
)
from app.bot.keyboards.reply import MENU_PREMIUM
from app.core.config import settings
from app.models.user import User
from app.services.payment_service import (
    cancel_payment,
    confirm_demo_payment,
    create_payment_intent,
)
from app.services.subscription_service import get_user_premium_summary
from app.services.utils import format_dt_uz, format_uzs

router = Router(name="premium")


async def _render_premium_overview(
    target: Message | CallbackQuery, session: AsyncSession, user: User
) -> None:
    summary = await get_user_premium_summary(session, user.id)
    price_str = format_uzs(settings.PREMIUM_PRICE_UZS)

    status_block = ""
    if summary["is_premium"]:
        source_map = {
            "paid": "Pullik obuna",
            "referral_bonus": "Referal bonusi",
            "admin_grant": "Administrator sovg‘asi",
            "demo": "Demo rejim (sinov)",
        }
        src_label = source_map.get(summary["source"] or "", "Faol")
        status_block = (
            "\n\n✅ <b>Sizda Premium obuna faol!</b>\n"
            f"• Turi: {src_label}\n"
            f"• Tugash sanasi: <b>{format_dt_uz(summary['expires_at'])}</b>\n"
            f"• Qolgan muddat: <b>{summary['days_remaining']} kun</b>\n"
            "<i>Obunani muddatidan oldin uzaytirsangiz, +365 kun joriy muddatga qo‘shiladi.</i>"
        )

    text = (
        "⭐ <b>PREMIUM OBUNA</b>\n\n"
        "• 12+ fan bo‘yicha darsliklar.\n"
        "• Barcha video darsliklardan foydalanish.\n"
        "• Barcha testlarni ishlash.\n"
        "• O‘qish jarayonini kuzatish.\n"
        "• Yangi qo‘shilgan darsliklardan foydalanish.\n"
        f"• {settings.PREMIUM_DURATION_DAYS} kun davomida cheklovsiz ta'lim olish.\n\n"
        f"💰 <b>Narxi:</b> {price_str} / {settings.PREMIUM_DURATION_DAYS} kun"
        f"{status_block}"
    )

    kb = premium_overview_keyboard(has_active=summary["is_premium"])
    if isinstance(target, CallbackQuery):
        await target.message.edit_text(text, parse_mode="HTML", reply_markup=kb)
    else:
        await target.answer(text, parse_mode="HTML", reply_markup=kb)


@router.message(F.text == MENU_PREMIUM)
async def show_premium_menu(
    message: Message, session: AsyncSession, db_user: User
) -> None:
    await _render_premium_overview(message, session, db_user)


@router.callback_query(MenuCb.filter(F.target == "premium"))
async def cb_premium_overview(
    callback: CallbackQuery, session: AsyncSession, db_user: User
) -> None:
    await callback.answer()
    await _render_premium_overview(callback, session, db_user)


@router.callback_query(PayCb.filter(F.action == "methods"))
async def cb_payment_methods(callback: CallbackQuery) -> None:
    await callback.answer()
    price_str = format_uzs(settings.PREMIUM_PRICE_UZS)
    text = (
        f"💳 <b>TO‘LOV USULINI TANLANG</b>\n\n"
        f"Obuna: ⭐ Premium ({settings.PREMIUM_DURATION_DAYS} kun)\n"
        f"Summa: <b>{price_str}</b>\n\n"
        "O‘zingizga qulay to‘lov tizimini tanlang:"
    )
    await callback.message.edit_text(
        text,
        parse_mode="HTML",
        reply_markup=payment_methods_keyboard(demo_enabled=settings.PAYMENT_DEMO_MODE),
    )


@router.callback_query(PayCb.filter(F.action == "create"))
async def cb_create_payment(
    callback: CallbackQuery,
    callback_data: PayCb,
    session: AsyncSession,
    db_user: User,
) -> None:
    provider = callback_data.provider
    try:
        intent = await create_payment_intent(session, db_user, provider)
    except ValueError as exc:
        await callback.answer(str(exc), show_alert=True)
        return

    await callback.answer()
    payment = intent["payment"]
    checkout_url = intent["checkout_url"]
    is_configured = intent["is_configured"]
    price_str = format_uzs(payment.amount_uzs)

    if provider == "demo":
        text = (
            "🧪 <b>DEMO TO‘LOV (TEST REJIMI)</b>\n\n"
            f"Buyurtma raqami: <code>{payment.merchant_trans_id}</code>\n"
            f"Summa: <b>{price_str}</b>\n\n"
            "⚠️ <i>Diqqat: Bu faqat tizimni sinovdan o‘tkazish uchun demo rejim. "
            "Haqiqiy pul yechilmaydi va real tushum hisobiga qo‘shilmaydi.</i>"
        )
    elif is_configured and checkout_url:
        text = (
            f"💳 <b>{provider.upper()} ORQALI TO‘LOV</b>\n\n"
            f"Buyurtma raqami: <code>{payment.merchant_trans_id}</code>\n"
            f"Summa: <b>{price_str}</b>\n"
            f"Muddat: <b>{settings.PREMIUM_DURATION_DAYS} kun</b>\n\n"
            "Quyidagi tugma orqali to‘lovni amalga oshiring. "
            "To‘lov tasdiqlanishi bilan Premium obuna avtomatik faollashadi!"
        )
    else:
        text = (
            f"⚙️ <b>{provider.upper()} INTEGRATSIYASI SOZLANMOQDA</b>\n\n"
            f"Buyurtma raqami: <code>{payment.merchant_trans_id}</code>\n"
            f"Summa: <b>{price_str}</b>\n\n"
            f"Hozircha serverda {provider.upper()} savdo kalitlari (Merchant ID / Secret Key) kiritilmagan. "
            "Haqiqiy kalitlar `.env` ga kiritilgach, to‘lov havolasi avtomatik ishlaydi."
            + ("\n\nSinov uchun orqaga qaytib <b>Demo to‘lov</b>dan foydalanishingiz mumkin." if settings.PAYMENT_DEMO_MODE else "")
        )

    await callback.message.edit_text(
        text,
        parse_mode="HTML",
        reply_markup=payment_checkout_keyboard(
            payment_id=payment.id,
            provider=provider,
            checkout_url=checkout_url,
            is_demo=(provider == "demo"),
        ),
    )


@router.callback_query(PayCb.filter(F.action == "demo_ok"))
async def cb_confirm_demo_payment(
    callback: CallbackQuery,
    callback_data: PayCb,
    session: AsyncSession,
    db_user: User,
) -> None:
    ok, msg, sub = await confirm_demo_payment(
        session, payment_id=callback_data.payment_id, user_id=db_user.id
    )
    if not ok or sub is None:
        await callback.answer(msg, show_alert=True)
        return

    await callback.answer("🎉 Premium faollashdi!", show_alert=False)
    await callback.message.edit_text(
        f"✅ <b>{msg}</b>\n\n"
        "🧪 Rejim: Demo (Sinov)\n"
        f"📅 Boshlanish sanasi: <b>{format_dt_uz(sub.started_at)}</b>\n"
        f"📅 Tugash sanasi: <b>{format_dt_uz(sub.expires_at)}</b>\n\n"
        "Endi barcha 12+ fanlar va testlardan foydalanishingiz mumkin! 📚",
        parse_mode="HTML",
    )


@router.callback_query(PayCb.filter(F.action == "cancel"))
async def cb_cancel_payment(
    callback: CallbackQuery,
    callback_data: PayCb,
    session: AsyncSession,
    db_user: User,
) -> None:
    ok, msg = await cancel_payment(
        session, payment_id=callback_data.payment_id, user_id=db_user.id
    )
    await callback.answer(msg, show_alert=not ok)
    if ok:
        await callback.message.edit_text(
            f"❌ {msg}\n\nIstagan vaqtda ⭐ <b>Premium obuna</b> bo‘limidan qayta urinib ko‘rishingiz mumkin.",
            parse_mode="HTML",
        )
