from __future__ import annotations

import html

from aiogram import F, Router
from aiogram.types import CallbackQuery, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot.keyboards.inline import CourseCb, FreeCb, MenuCb
from app.bot.keyboards.reply import MENU_FREE_COURSE
from app.models.user import User
from app.services.content_service import get_course, get_subject, list_courses, list_subjects
from app.services.user_service import claim_free_course, get_unlocked_course_ids

router = Router(name="free_course")


def _free_subjects_kb(subject_rows: list[dict]):
    builder = InlineKeyboardBuilder()
    for row in subject_rows:
        subj = row["subject"]
        builder.button(
            text=f"{subj.icon} {subj.name}",
            callback_data=FreeCb(action="subj", id=subj.id),
        )
    builder.adjust(2)
    return builder.as_markup()


@router.message(F.text == MENU_FREE_COURSE)
async def show_free_course_menu(
    message: Message, session: AsyncSession, db_user: User
) -> None:
    can_pick_initial = db_user.free_course_id is None
    has_extra_credits = db_user.extra_free_course_credits > 0

    if can_pick_initial or has_extra_credits:
        subject_rows = await list_subjects(session, active_only=True)
        if can_pick_initial:
            intro = (
                "🎁 <b>BEPUL DARSLIK TANLASH</b>\n\n"
                "Har bir yangi foydalanuvchi o‘zi xohlagan <b>1 ta darslikni mutlaqo bepul</b> olish huquqiga ega!\n"
                "Tanlangan darslikdagi barcha video darslar va testlar siz uchun doimiy ochiq bo‘ladi.\n\n"
                "👇 Avval faningizni tanlang:"
            )
        else:
            intro = (
                f"🎁 <b>QO‘SHIMCHA BEPUL DARSLIK ({db_user.extra_free_course_credits} ta imkoniyat)</b>\n\n"
                "Referal bonusi orqali sizda qo‘shimcha bepul darslik ochish imkoniyati mavjud!\n\n"
                "👇 Fanni tanlang:"
            )
        await message.answer(
            intro, parse_mode="HTML", reply_markup=_free_subjects_kb(subject_rows)
        )
        return

    # User has already claimed their 1 free course and has 0 extra credits
    free_course = db_user.free_course
    builder = InlineKeyboardBuilder()
    if free_course:
        builder.button(
            text=f"📖 «{free_course.title}» ni ochish",
            callback_data=CourseCb(action="view", id=free_course.id),
        )
    builder.button(
        text="⭐ Premium obuna olish",
        callback_data=MenuCb(target="premium"),
    )
    builder.adjust(1)

    text = (
        "🎁 <b>BEPUL DARSLIK HOLATI</b>\n\n"
        f"Siz bepul darslik olish imkoniyatidan foydalangansiz:\n"
        f"• Tanlangan darslik: <b>{html.escape(free_course.title) if free_course else 'Mavjud'}</b>\n\n"
        "Qolgan barcha fanlar va darsliklarni ochish uchun ⭐ <b>Premium obuna</b> olishingiz "
        "yoki 🎯 <b>Referal tizimi</b> orqali 3 ta do‘stingizni taklif qilib yana bepul darslik olishingiz mumkin!"
    )
    await message.answer(text, parse_mode="HTML", reply_markup=builder.as_markup())


@router.callback_query(FreeCb.filter(F.action == "subjects"))
async def cb_free_subjects(callback: CallbackQuery, session: AsyncSession) -> None:
    await callback.answer()
    subject_rows = await list_subjects(session, active_only=True)
    await callback.message.edit_text(
        "🎁 <b>Bepul darslik uchun fanni tanlang:</b>",
        parse_mode="HTML",
        reply_markup=_free_subjects_kb(subject_rows),
    )


@router.callback_query(FreeCb.filter(F.action == "subj"))
async def cb_free_subject_courses(
    callback: CallbackQuery,
    callback_data: FreeCb,
    session: AsyncSession,
    db_user: User,
) -> None:
    await callback.answer()
    subject = await get_subject(session, callback_data.id)
    if subject is None:
        await callback.message.edit_text("❌ Fan topilmadi.")
        return

    course_rows = await list_courses(session, subject_id=subject.id, active_only=True)
    unlocked_ids = await get_unlocked_course_ids(session, db_user)

    builder = InlineKeyboardBuilder()
    selectable = 0
    for row in course_rows:
        course = row["course"]
        if course.is_free or course.id in unlocked_ids:
            continue
        selectable += 1
        builder.button(
            text=f"🎁 {course.title} ({row['lessons_count']} dars)",
            callback_data=FreeCb(action="course", id=course.id),
        )
    builder.button(text="🔙 Fanlarga qaytish", callback_data=FreeCb(action="subjects"))
    builder.adjust(1)

    if selectable == 0:
        msg = f"{subject.icon} <b>{html.escape(subject.name)}</b> bo‘yicha tanlash mumkin bo‘lgan yangi pullik darslik qolmadi."
    else:
        msg = (
            f"{subject.icon} <b>{html.escape(subject.name)}</b>\n\n"
            "Bepul ochmoqchi bo‘lgan darsligingizni tanlang:"
        )
    await callback.message.edit_text(msg, parse_mode="HTML", reply_markup=builder.as_markup())


@router.callback_query(FreeCb.filter(F.action == "course"))
async def cb_free_course_confirm_prompt(
    callback: CallbackQuery,
    callback_data: FreeCb,
    session: AsyncSession,
    db_user: User,
) -> None:
    await callback.answer()
    course = await get_course(session, callback_data.id)
    if course is None or not course.is_active:
        await callback.message.edit_text("❌ Darslik topilmadi.")
        return

    if db_user.free_course_id is not None and db_user.extra_free_course_credits <= 0:
        await callback.message.edit_text(
            "⛔ Siz bir martalik bepul darslik imkoniyatidan allaqachon foydalangansiz."
        )
        return

    builder = InlineKeyboardBuilder()
    builder.button(
        text="✅ Ha, shu darslikni tanlayman",
        callback_data=FreeCb(action="confirm", id=course.id),
    )
    builder.button(
        text="🔙 Boshqa darslik tanlash",
        callback_data=FreeCb(action="subj", id=course.subject_id),
    )
    builder.adjust(1)

    text = (
        f"🎁 <b>Tasdiqlash</b>\n\n"
        f"Siz <b>«{html.escape(course.title)}»</b> darsligini bepul sifatida tanlamoqdasiz.\n\n"
        "⚠️ <i>Eslatma: Bir martalik bepul darslik tanlangandan so‘ng uni almashtirib bo‘lmaydi va u Telegram ID ingizga doimiy biriktiriladi.</i>\n\n"
        "Tasdiqlaysizmi?"
    )
    await callback.message.edit_text(text, parse_mode="HTML", reply_markup=builder.as_markup())


@router.callback_query(FreeCb.filter(F.action == "confirm"))
async def cb_free_course_confirm(
    callback: CallbackQuery,
    callback_data: FreeCb,
    session: AsyncSession,
    db_user: User,
) -> None:
    ok, msg = await claim_free_course(session, db_user.id, callback_data.id)
    await callback.answer("✅ Bajarildi!" if ok else "⚠️ Xatolik", show_alert=not ok)

    if ok:
        builder = InlineKeyboardBuilder()
        builder.button(
            text="🎬 Darslikni hoziroq boshlash",
            callback_data=CourseCb(action="view", id=callback_data.id),
        )
        builder.adjust(1)
        await callback.message.edit_text(
            f"{msg}\n\nEndi ushbu darslikning barcha videolari va testlari siz uchun ochiq!",
            parse_mode="HTML",
            reply_markup=builder.as_markup(),
        )
    else:
        await callback.message.edit_text(f"❌ {msg}")
