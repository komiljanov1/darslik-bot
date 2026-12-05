from __future__ import annotations

import html
import json
import logging

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import BufferedInputFile, CallbackQuery, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot.keyboards.inline import AdminCb
from app.bot.keyboards.reply import cancel_keyboard, main_menu_keyboard
from app.bot.states.states import AdminUploadStates
from app.core.config import settings
from app.models.admin import AdminUser
from app.models.user import User
from app.schemas.content import LessonCreate
from app.services.admin_service import get_dashboard_statistics, record_audit_log
from app.services.content_service import (
    attach_video_file_id,
    create_lesson,
    export_video_file_ids,
    get_course,
    get_next_lesson_order,
    list_courses,
    list_lessons,
    list_subjects,
)
from app.services.utils import format_uzs

logger = logging.getLogger(__name__)
router = Router(name="admin_upload")


async def _is_bot_admin(session: AsyncSession, telegram_id: int) -> bool:
    if telegram_id in settings.admin_telegram_id_set:
        return True
    res = await session.execute(
        select(AdminUser.id).where(
            AdminUser.telegram_id == telegram_id,
            AdminUser.is_active.is_(True),
        )
    )
    return res.scalar_one_or_none() is not None


def _admin_main_kb():
    builder = InlineKeyboardBuilder()
    builder.button(
        text="➕ Yangi video darslik yuklash",
        callback_data=AdminCb(action="upload_new"),
    )
    builder.button(
        text="🎬 Mavjud darsga video biriktirish",
        callback_data=AdminCb(action="attach"),
    )
    builder.button(
        text="📊 Platforma statistikasi",
        callback_data=AdminCb(action="stats"),
    )
    builder.button(
        text="💾 file_id zaxira eksport (JSON)",
        callback_data=AdminCb(action="export"),
    )
    builder.adjust(1)
    return builder.as_markup()


@router.message(Command("admin"))
async def cmd_admin(
    message: Message, state: FSMContext, session: AsyncSession
) -> None:
    if message.from_user is None or not await _is_bot_admin(session, message.from_user.id):
        await message.answer("⛔ Sizda administrator huquqi mavjud emas.")
        return
    await state.clear()
    await message.answer(
        "🛠 <b>BOT ADMINISTRATOR PANELI</b>\n\n"
        "Bu yerdan Telegram video darsliklarini to‘g‘ridan-to‘g‘ri bazaga <code>file_id</code> orqali yuklashingiz "
        "va tezkor statistikani ko‘rishingiz mumkin:",
        parse_mode="HTML",
        reply_markup=_admin_main_kb(),
    )


@router.callback_query(AdminCb.filter(F.action == "menu"))
async def cb_admin_menu(
    callback: CallbackQuery, state: FSMContext, session: AsyncSession
) -> None:
    if not await _is_bot_admin(session, callback.from_user.id):
        await callback.answer("⛔ Ruxsat yo‘q.", show_alert=True)
        return
    await callback.answer()
    await state.clear()
    await callback.message.edit_text(
        "🛠 <b>BOT ADMINISTRATOR PANELI</b>\n\nAmalni tanlang:",
        parse_mode="HTML",
        reply_markup=_admin_main_kb(),
    )


@router.callback_query(AdminCb.filter(F.action == "stats"))
async def cb_admin_stats(callback: CallbackQuery, session: AsyncSession) -> None:
    if not await _is_bot_admin(session, callback.from_user.id):
        await callback.answer("⛔ Ruxsat yo‘q.", show_alert=True)
        return
    await callback.answer()
    s = await get_dashboard_statistics(session)
    text = (
        "📊 <b>QISQA STATISTIKA</b>\n\n"
        f"👥 Jami foydalanuvchilar: <b>{s['total_users']}</b> (bugun: +{s['today_new_users']})\n"
        f"⭐ Faol Premium: <b>{s['active_premium_users']}</b> (pullik: {s['paid_premium_users']}, bonus: {s['bonus_premium_users']})\n"
        f"🎁 Bepul darslik olganlar: <b>{s['free_course_claimers']}</b>\n"
        f"💰 Jami haqiqiy tushum: <b>{format_uzs(s['total_real_revenue_uzs'])}</b>\n"
        f"🎯 Referallar: <b>{s['total_referrals']}</b>\n"
        f"🎬 Tugatilgan darslar: <b>{s['total_lessons_completed']}</b>\n"
        f"📝 Ishlangan testlar: <b>{s['total_test_attempts']}</b> (o‘rtacha: {s['average_test_score']}%)"
    )
    builder = InlineKeyboardBuilder()
    builder.button(text="🔙 Orqaga", callback_data=AdminCb(action="menu"))
    await callback.message.edit_text(
        text, parse_mode="HTML", reply_markup=builder.as_markup()
    )


@router.callback_query(AdminCb.filter(F.action == "export"))
async def cb_admin_export_file_ids(
    callback: CallbackQuery, session: AsyncSession
) -> None:
    if not await _is_bot_admin(session, callback.from_user.id):
        await callback.answer("⛔ Ruxsat yo‘q.", show_alert=True)
        return
    await callback.answer("Eksport tayyorlanmoqda...")
    items = await export_video_file_ids(session)
    payload = json.dumps(
        [item.model_dump() for item in items], ensure_ascii=False, indent=2
    ).encode("utf-8")
    doc = BufferedInputFile(payload, filename="video_file_ids_backup.json")
    await callback.message.answer_document(
        document=doc,
        caption=f"💾 Jami {len(items)} ta darslikning video file_id zaxira fayli.",
    )


@router.callback_query(AdminCb.filter(F.action.in_({"upload_new", "attach"})))
async def cb_admin_start_upload(
    callback: CallbackQuery,
    callback_data: AdminCb,
    state: FSMContext,
    session: AsyncSession,
) -> None:
    if not await _is_bot_admin(session, callback.from_user.id):
        await callback.answer("⛔ Ruxsat yo‘q.", show_alert=True)
        return
    await callback.answer()
    await state.set_state(AdminUploadStates.choosing_subject)
    await state.update_data(mode=callback_data.action)

    subjects = await list_subjects(session, active_only=False)
    builder = InlineKeyboardBuilder()
    for row in subjects:
        subj = row["subject"]
        builder.button(
            text=f"{subj.icon} {subj.name}",
            callback_data=AdminCb(action="subj", id=subj.id),
        )
    builder.button(text="❌ Bekor qilish", callback_data=AdminCb(action="menu"))
    builder.adjust(2)

    await callback.message.edit_text(
        "1️⃣ Avval <b>fanni</b> tanlang:",
        parse_mode="HTML",
        reply_markup=builder.as_markup(),
    )


@router.callback_query(AdminUploadStates.choosing_subject, AdminCb.filter(F.action == "subj"))
async def cb_admin_pick_subject(
    callback: CallbackQuery,
    callback_data: AdminCb,
    state: FSMContext,
    session: AsyncSession,
) -> None:
    await callback.answer()
    courses = await list_courses(session, subject_id=callback_data.id, active_only=False)
    if not courses:
        await callback.message.edit_text(
            "⚠️ Bu fanda hali darslik yo‘q. Avval Web Admin Panel orqali darslik yarating."
        )
        await state.clear()
        return

    await state.set_state(AdminUploadStates.choosing_course)
    builder = InlineKeyboardBuilder()
    for row in courses:
        c = row["course"]
        builder.button(
            text=f"📖 {c.title} ({row['lessons_count']} dars)",
            callback_data=AdminCb(action="crs", id=c.id),
        )
    builder.button(text="❌ Bekor qilish", callback_data=AdminCb(action="menu"))
    builder.adjust(1)
    await callback.message.edit_text(
        "2️⃣ Endi <b>darslikni (kursni)</b> tanlang:",
        parse_mode="HTML",
        reply_markup=builder.as_markup(),
    )


@router.callback_query(AdminUploadStates.choosing_course, AdminCb.filter(F.action == "crs"))
async def cb_admin_pick_course(
    callback: CallbackQuery,
    callback_data: AdminCb,
    state: FSMContext,
    session: AsyncSession,
) -> None:
    await callback.answer()
    data = await state.get_data()
    course_id = callback_data.id
    await state.update_data(course_id=course_id)

    if data.get("mode") == "attach":
        lessons = await list_lessons(session, course_id=course_id, active_only=False)
        if not lessons:
            await callback.message.edit_text("⚠️ Bu kursda darslar topilmadi.")
            await state.clear()
            return
        await state.set_state(AdminUploadStates.choosing_existing_lesson)
        builder = InlineKeyboardBuilder()
        for l in lessons:
            mark = "✅" if l.telegram_file_id else "⚪"
            builder.button(
                text=f"{mark} {l.order_num}. {l.title}",
                callback_data=AdminCb(action="les", id=l.id),
            )
        builder.button(text="❌ Bekor qilish", callback_data=AdminCb(action="menu"))
        builder.adjust(1)
        await callback.message.edit_text(
            "3️⃣ Video biriktiriladigan <b>darsni</b> tanlang:",
            parse_mode="HTML",
            reply_markup=builder.as_markup(),
        )
        return

    await state.set_state(AdminUploadStates.entering_title)
    await callback.message.answer(
        "3️⃣ Yangi dars nomini kiriting (masalan: <i>Logarifmik tenglamalar</i>):",
        parse_mode="HTML",
        reply_markup=cancel_keyboard(),
    )


@router.callback_query(
    AdminUploadStates.choosing_existing_lesson, AdminCb.filter(F.action == "les")
)
async def cb_admin_pick_existing_lesson(
    callback: CallbackQuery,
    callback_data: AdminCb,
    state: FSMContext,
) -> None:
    await callback.answer()
    await state.update_data(lesson_id=callback_data.id)
    await state.set_state(AdminUploadStates.waiting_video)
    await callback.message.answer(
        "🎬 Endi ushbu dars uchun <b>video faylni</b> shu yerga yuboring:",
        parse_mode="HTML",
        reply_markup=cancel_keyboard(),
    )


@router.message(AdminUploadStates.entering_title, F.text)
async def msg_admin_lesson_title(message: Message, state: FSMContext) -> None:
    title = message.text.strip()
    if len(title) < 2:
        await message.answer("Iltimos, kamida 2 ta belgidan iborat nom kiriting.")
        return
    await state.update_data(title=title)
    await state.set_state(AdminUploadStates.entering_description)
    await message.answer(
        "4️⃣ Dars haqida qisqacha tavsif kiriting (o‘tkazib yuborish uchun <code>-</code> yuboring):",
        parse_mode="HTML",
    )


@router.message(AdminUploadStates.entering_description, F.text)
async def msg_admin_lesson_desc(
    message: Message, state: FSMContext, session: AsyncSession
) -> None:
    raw = message.text.strip()
    desc = "" if raw == "-" else raw
    data = await state.get_data()
    suggested_order = await get_next_lesson_order(session, data["course_id"])
    await state.update_data(description=desc, suggested_order=suggested_order)
    await state.set_state(AdminUploadStates.entering_order)
    await message.answer(
        f"5️⃣ Dars tartib raqamini kiriting (tavsiya etilgan: <code>{suggested_order}</code>):",
        parse_mode="HTML",
    )


@router.message(AdminUploadStates.entering_order, F.text)
async def msg_admin_lesson_order(message: Message, state: FSMContext) -> None:
    raw = message.text.strip()
    if not raw.isdigit() or int(raw) < 1:
        await message.answer("Iltimos, musbat butun son kiriting (masalan: 1, 2, 3).")
        return
    await state.update_data(order_num=int(raw))
    await state.set_state(AdminUploadStates.waiting_video)
    await message.answer(
        "🎬 Ajoyib! Endi Telegram orqali <b>video faylni</b> yuboring:",
        parse_mode="HTML",
    )


@router.message(AdminUploadStates.waiting_video, F.video)
async def msg_admin_receive_video(
    message: Message,
    state: FSMContext,
    session: AsyncSession,
    db_user: User,
) -> None:
    if not await _is_bot_admin(session, message.from_user.id):
        await state.clear()
        return

    video = message.video
    data = await state.get_data()
    backup_msg_id = None

    if settings.backup_channel_id_int is not None:
        try:
            copied = await message.bot.copy_message(
                chat_id=settings.backup_channel_id_int,
                from_chat_id=message.chat.id,
                message_id=message.message_id,
            )
            backup_msg_id = copied.message_id
        except Exception as exc:
            logger.warning("Video backup kanalga nusxalanmadi: %s", exc)

    if data.get("mode") == "attach" and data.get("lesson_id"):
        lesson = await attach_video_file_id(
            session=session,
            lesson_id=data["lesson_id"],
            file_id=video.file_id,
            file_unique_id=video.file_unique_id,
            duration_seconds=video.duration,
            backup_channel_message_id=backup_msg_id,
        )
        action_name = "attach_video_telegram"
    else:
        lesson = await create_lesson(
            session,
            LessonCreate(
                course_id=data["course_id"],
                title=data["title"],
                description=data.get("description", ""),
                order_num=data["order_num"],
                telegram_file_id=video.file_id,
                telegram_file_unique_id=video.file_unique_id,
                duration_seconds=video.duration,
                is_active=True,
            ),
        )
        if backup_msg_id is not None:
            lesson.backup_channel_message_id = backup_msg_id
        action_name = "upload_video_telegram"

    await record_audit_log(
        session=session,
        actor_name=f"tg:{db_user.telegram_id}",
        action=action_name,
        entity_type="lesson",
        entity_id=lesson.id if lesson else None,
        details={
            "file_id": video.file_id,
            "file_unique_id": video.file_unique_id,
            "duration": video.duration,
        },
    )

    course = await get_course(session, lesson.course_id) if lesson else None
    await state.clear()
    await message.answer(
        "✅ <b>Video muvaffaqiyatli saqlandi!</b>\n\n"
        f"📖 Darslik: {html.escape(course.title) if course else ''}\n"
        f"🎬 Dars: <b>{lesson.order_num}. {html.escape(lesson.title)}</b>\n"
        f"🆔 file_id: <code>{video.file_id}</code>",
        parse_mode="HTML",
        reply_markup=main_menu_keyboard(),
    )


@router.message(AdminUploadStates.waiting_video)
async def msg_admin_waiting_video_invalid(message: Message) -> None:
    await message.answer(
        "⚠️ Iltimos, oddiy fayl yoki matn emas, aynan <b>video</b> yuboring (yoki ❌ Bekor qilish ni bosing).",
        parse_mode="HTML",
    )
