from __future__ import annotations

from aiogram import F, Router
from aiogram.types import Message
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot.keyboards.inline import referral_share_keyboard
from app.bot.keyboards.reply import MENU_REFERRAL
from app.core.config import settings
from app.models.user import User
from app.services.referral_service import get_user_referral_stats

router = Router(name="referral")


@router.message(F.text == MENU_REFERRAL)
async def show_referral_menu(
    message: Message, session: AsyncSession, db_user: User
) -> None:
    bot_username = settings.BOT_USERNAME.lstrip("@")
    try:
        me = await message.bot.get_me()
        if me.username:
            bot_username = me.username
    except Exception:
        pass

    ref_link = f"https://t.me/{bot_username}?start=ref_{db_user.telegram_id}"
    stats = await get_user_referral_stats(session, db_user)

    text = (
        "🎯 <b>DO‘STLARINGIZNI TAKLIF QILING!</b>\n\n"
        "Sizning maxsus havolangiz orqali do‘stlaringizni platformaga taklif qiling va bonuslarga ega bo‘ling.\n\n"
        f"🔗 <b>Shaxsiy referal havolangiz:</b>\n<code>{ref_link}</code>\n\n"
        "📊 <b>Sizning ko‘rsatkichlaringiz:</b>\n"
        f"• Taklif qilingan foydalanuvchilar soni: <b>{stats['total_invited']} ta</b>\n"
        f"• Muvaffaqiyatli ro‘yxatdan o‘tganlar: <b>{stats['qualified_count']} ta</b>\n"
        f"• Qo‘lga kiritilgan bonuslar soni: <b>{stats['rewards_count']} ta</b>\n"
        f"• Ishlatilmagan bepul darslik bonusi: <b>{stats['extra_free_course_credits']} ta</b>\n\n"
        "🏆 <b>Referal bonus tizimi:</b>\n"
        "• 3 ta haqiqiy taklif — <b>1 ta qo‘shimcha bepul darslik</b>\n"
        "• 5 ta haqiqiy taklif — <b>30 kunlik Premium obuna</b>\n"
        "• 10 ta haqiqiy taklif — <b>90 kunlik Premium obuna</b>\n\n"
        "<i>⚠️ Eslatma: Faqat botga ilk bor kirgan yangi foydalanuvchilar hisobga olinadi.</i>"
    )

    await message.answer(
        text,
        parse_mode="HTML",
        reply_markup=referral_share_keyboard(ref_link),
        disable_web_page_preview=True,
    )
