from __future__ import annotations

import html

from aiogram import F, Router
from aiogram.types import Message
from aiogram.utils.keyboard import InlineKeyboardBuilder
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot.keyboards.inline import MenuCb
from app.bot.keyboards.reply import MENU_PROFILE
from app.models.user import User
from app.services.user_service import get_user_profile_stats
from app.services.utils import format_dt_uz

router = Router(name="profile")


@router.message(F.text == MENU_PROFILE)
async def show_user_profile(
    message: Message, session: AsyncSession, db_user: User
) -> None:
    stats = await get_user_profile_stats(session, db_user)

    if stats["is_premium"]:
        source_labels = {
            "paid": "⭐ Faol (Pullik)",
            "referral_bonus": "⭐ Faol (Referal bonusi)",
            "admin_grant": "⭐ Faol (Admin)",
            "demo": "🧪 Faol (Demo rejim)",
        }
        premium_status = source_labels.get(stats["premium_source"] or "", "⭐ Faol")
        start_str = format_dt_uz(stats["premium_started_at"], include_time=False)
        end_str = format_dt_uz(stats["premium_expires_at"], include_time=False)
    else:
        premium_status = "❌ Faol emas (Oddiy tarif)"
        start_str = "—"
        end_str = "—"

    free_course_str = (
        html.escape(stats["free_course_title"])
        if stats["free_course_title"]
        else "Hali tanlanmagan (🎁 Bepul darslik bo‘limidan tanlang)"
    )

    text = (
        "👤 <b>MENING PROFILIM</b>\n\n"
        f"• <b>Ism:</b> {html.escape(db_user.full_name)}\n"
        f"• <b>Telegram ID:</b> <code>{db_user.telegram_id}</code>\n"
        f"• <b>Ro‘yxatdan o‘tgan sana:</b> {format_dt_uz(db_user.created_at, include_time=False)}\n"
        f"• <b>Premium holati:</b> {premium_status}\n"
        f"• <b>Obuna boshlanish sanasi:</b> {start_str}\n"
        f"• <b>Obuna tugash sanasi:</b> {end_str}\n"
        f"• <b>Bepul darslik:</b> {free_course_str}\n"
        f"• <b>Ko‘rilgan videolar:</b> {stats['completed_lessons_count']} ta\n"
        f"• <b>Ishlangan testlar:</b> {stats['test_attempts_count']} ta\n"
        f"• <b>O‘rtacha test natijasi:</b> {stats['average_test_score']}%\n"
        f"• <b>Referal soni:</b> {stats['referrals_count']} ta"
    )

    builder = InlineKeyboardBuilder()
    if not stats["is_premium"]:
        builder.button(text="⭐ Premium sotib olish", callback_data=MenuCb(target="premium"))
    builder.button(text="📚 Fanlar", callback_data=MenuCb(target="subjects"))
    builder.adjust(1)

    await message.answer(text, parse_mode="HTML", reply_markup=builder.as_markup())
