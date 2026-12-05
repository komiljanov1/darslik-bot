from __future__ import annotations

import html

from aiogram import F, Router
from aiogram.types import Message
from aiogram.utils.keyboard import InlineKeyboardBuilder
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot.keyboards.inline import LessonCb, MenuCb
from app.bot.keyboards.reply import MENU_PROGRESS
from app.models.user import User
from app.services.progress_service import get_user_learning_overview
from app.services.utils import format_dt_uz, progress_bar

router = Router(name="progress")


@router.message(F.text == MENU_PROGRESS)
async def show_learning_progress(
    message: Message, session: AsyncSession, db_user: User
) -> None:
    overview = await get_user_learning_overview(session, db_user)

    if not overview["subjects"]:
        builder = InlineKeyboardBuilder()
        builder.button(text="📚 Fanlarni ko‘rish", callback_data=MenuCb(target="subjects"))
        await message.answer(
            "📈 <b>MENING O‘QISH JARAYONIM</b>\n\n"
            "Siz hali birorta darslikni boshlamagansiz.\n"
            "📚 <b>Fanlar</b> yoki 🎁 <b>Bepul darslik</b> bo‘limidan o‘qishni boshlang!",
            parse_mode="HTML",
            reply_markup=builder.as_markup(),
        )
        return

    lines = ["📈 <b>MENING O‘QISH JARAYONIM</b>\n"]
    for item in overview["subjects"]:
        bar = progress_bar(item["percent"], length=8)
        lines.append(
            f"{item['icon']} <b>{html.escape(item['subject_name'])}:</b> {item['percent']}%\n"
            f"   {bar} ({item['completed_lessons']}/{item['total_lessons']} dars)"
        )

    lines.append("\n📊 <b>Jami statistika:</b>")
    lines.append(f"• Ko‘rilgan darslar: <b>{overview['completed_lessons']} ta</b>")
    lines.append(f"• Tugallanmagan darslar: <b>{overview['incomplete_lessons']} ta</b>")
    lines.append(f"• Boshlangan fanlar: <b>{overview['started_subjects_count']} ta</b>")
    lines.append(f"• Umumiy o‘zlashtirish: <b>{overview['overall_percent']}%</b>")
    lines.append(
        f"• Oxirgi faoliyat: <b>{format_dt_uz(overview['last_activity_at'])}</b>"
    )

    builder = InlineKeyboardBuilder()
    last_lesson = overview["last_lesson"]
    if last_lesson is not None and last_lesson.is_active:
        lines.append(
            f"\n📍 Oxirgi ko‘rilgan dars: <b>{last_lesson.order_num}-dars. {html.escape(last_lesson.title)}</b>"
        )
        builder.button(
            text="▶️ Davom ettirish",
            callback_data=LessonCb(action="view", id=last_lesson.id),
        )
    builder.button(text="📚 Fanlarga o‘tish", callback_data=MenuCb(target="subjects"))
    builder.adjust(1)

    await message.answer(
        "\n".join(lines), parse_mode="HTML", reply_markup=builder.as_markup()
    )
