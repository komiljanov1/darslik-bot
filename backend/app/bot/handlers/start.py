from __future__ import annotations

import logging
from typing import Optional

from aiogram import F, Router
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.types import Message
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot.keyboards.reply import MENU_HELP, main_menu_keyboard
from app.core.config import settings
from app.models.user import User
from app.services.referral_service import process_referral_on_start

logger = logging.getLogger(__name__)
router = Router(name="start")

WELCOME_TEXT = (
    "Assalomu alaykum! Ta'lim platformamizga xush kelibsiz!\n\n"
    "Bu yerda siz 12 dan ortiq fan bo‘yicha sifatli video darsliklarni tomosha qilishingiz, "
    "testlar orqali bilimingizni tekshirishingiz va o‘z natijalaringizni kuzatishingiz mumkin.\n\n"
    "Bilim olishni bugundan boshlang!"
)


def _parse_referrer_id(args: Optional[str]) -> Optional[int]:
    if not args:
        return None
    raw = args.strip()
    if raw.startswith("ref_"):
        candidate = raw[4:].strip()
        if candidate.isdigit():
            return int(candidate)
    return None


@router.message(CommandStart())
async def cmd_start(
    message: Message,
    command: CommandObject,
    state: FSMContext,
    session: AsyncSession,
    db_user: User,
    is_new_user: bool = False,
) -> None:
    await state.clear()

    referrer_tg_id = _parse_referrer_id(command.args)
    if referrer_tg_id is not None:
        ref_result = await process_referral_on_start(
            session=session,
            user=db_user,
            is_new_user=is_new_user,
            referrer_telegram_id=referrer_tg_id,
        )
        if ref_result["recorded"] and ref_result["referrer"] is not None:
            referrer: User = ref_result["referrer"]
            notify_lines = [
                f"🎉 Sizning referal havolangiz orqali yangi foydalanuvchi ro‘yxatdan o‘tdi: <b>{db_user.full_name}</b>",
                f"👥 Jami tasdiqlangan takliflaringiz: <b>{ref_result['qualified_count']} ta</b>",
            ]
            for rw in ref_result["new_rewards"]:
                notify_lines.append(f"🏆 Yangi bonus ochildi: <b>{rw['label']}</b>!")
            try:
                await message.bot.send_message(
                    chat_id=referrer.telegram_id,
                    text="\n".join(notify_lines),
                    parse_mode="HTML",
                )
            except Exception as exc:
                logger.warning("Referal egasiga xabar yuborilmadi: %s", exc)

    await message.answer(WELCOME_TEXT, reply_markup=main_menu_keyboard())


@router.message(Command("menu"))
@router.message(Command("cancel"))
@router.message(F.text == "❌ Bekor qilish")
async def cmd_menu(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(
        "🏠 Asosiy menyu. Kerakli bo‘limni tanlang:",
        reply_markup=main_menu_keyboard(),
    )


@router.message(F.text == MENU_HELP)
@router.message(Command("help"))
async def cmd_help(message: Message) -> None:
    text = (
        "💬 <b>YORDAM VA QO‘LLANMA</b>\n\n"
        "📚 <b>Fanlar:</b> 12 dan ortiq fanlar, darsliklar va video darslar.\n"
        "🎁 <b>Bepul darslik:</b> Har bir yangi foydalanuvchi 1 ta darslikni bepul tanlashi mumkin.\n"
        f"⭐ <b>Premium obuna:</b> Yiliga {settings.PREMIUM_PRICE_UZS:,} so‘m ({settings.PREMIUM_DURATION_DAYS} kun) — barcha darslik va testlar cheklovsiz ochiladi.\n"
        "📈 <b>O‘qish jarayonim:</b> Ko‘rilgan darslar, foizlar va oxirgi joydan davom ettirish.\n"
        "📝 <b>Testlar:</b> Har bir darslik uchun 4 variantli testlar va batafsil tahlil.\n"
        "🎯 <b>Referal tizimi:</b> Do‘stlarni taklif qilib bepul darslik (3 ta) hamda 30 kunlik (5 ta) va 90 kunlik (10 ta) Premium yutib oling.\n\n"
        f"👨‍💻 Texnik yordam: {settings.SUPPORT_USERNAME}"
    ).replace(",", " ")
    await message.answer(text, parse_mode="HTML", reply_markup=main_menu_keyboard())
