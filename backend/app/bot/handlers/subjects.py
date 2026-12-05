from __future__ import annotations

import html
import logging

from aiogram import F, Router
from aiogram.types import CallbackQuery, Message
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot.keyboards.inline import (
    CourseCb,
    LessonCb,
    MenuCb,
    SubjectCb,
    course_lessons_keyboard,
    lesson_player_keyboard,
    locked_course_keyboard,
    subject_courses_keyboard,
    subjects_keyboard,
)
from app.bot.keyboards.reply import MENU_SUBJECTS
from app.models.user import User
from app.services.content_service import (
    get_course,
    get_lesson,
    get_lesson_neighbors,
    get_subject,
    list_courses,
    list_lessons,
    list_subjects,
)
from app.services.progress_service import (
    get_completed_lesson_ids,
    get_course_progress,
    record_lesson_view,
    mark_lesson_completed,
)
from app.services.test_service import list_tests
from app.services.user_service import check_course_access

logger = logging.getLogger(__name__)
router = Router(name="subjects")


async def _send_subjects_list(target: Message | CallbackQuery, session: AsyncSession) -> None:
    subject_rows = await list_subjects(session, active_only=True)
    if not subject_rows:
        msg = "Hozircha faol fanlar mavjud emas."
        if isinstance(target, CallbackQuery):
            await target.message.edit_text(msg)
        else:
            await target.answer(msg)
        return

    text = (
        "📚 <b>FANLAR KATALOGI</b>\n\n"
        "O‘rganmoqchi bo‘lgan faningizni tanlang. Har bir fanda darsliklar, video darslar va testlar mavjud:"
    )
    kb = subjects_keyboard(subject_rows)
    if isinstance(target, CallbackQuery):
        await target.message.edit_text(text, parse_mode="HTML", reply_markup=kb)
    else:
        await target.answer(text, parse_mode="HTML", reply_markup=kb)


@router.message(F.text == MENU_SUBJECTS)
async def show_subjects(message: Message, session: AsyncSession) -> None:
    await _send_subjects_list(message, session)


@router.callback_query(MenuCb.filter(F.target == "subjects"))
async def cb_subjects_menu(callback: CallbackQuery, session: AsyncSession) -> None:
    await callback.answer()
    await _send_subjects_list(callback, session)


@router.callback_query(SubjectCb.filter())
async def cb_subject_detail(
    callback: CallbackQuery,
    callback_data: SubjectCb,
    session: AsyncSession,
    db_user: User,
) -> None:
    await callback.answer()
    subject = await get_subject(session, callback_data.id)
    if subject is None or not subject.is_active:
        await callback.message.edit_text("❌ Fan topilmadi.")
        return

    course_rows = await list_courses(session, subject_id=subject.id, active_only=True)
    courses_with_access = []
    lines = [
        f"{subject.icon} <b>{html.escape(subject.name)}</b>",
        f"\n{html.escape(subject.description)}\n",
        "📖 <b>Mavjud darsliklar:</b>",
    ]

    for row in course_rows:
        course = row["course"]
        unlocked, reason = await check_course_access(session, db_user, course)
        status_label = (
            "🆓 Bepul"
            if reason == "free_platform"
            else ("🎁 Sizning bepul darsligingiz" if reason in ("claimed_free", "referral_unlocked") else ("⭐ Premium (Ochiq)" if unlocked else "🔒 Premium"))
        )
        lines.append(
            f"• <b>{html.escape(course.title)}</b> — {row['lessons_count']} ta video dars | {status_label}"
        )
        courses_with_access.append(
            {
                "course": course,
                "lessons_count": row["lessons_count"],
                "unlocked": unlocked,
            }
        )

    if not course_rows:
        lines.append("Hozircha bu fan bo‘yicha darsliklar qo‘shilmagan.")

    await callback.message.edit_text(
        "\n".join(lines),
        parse_mode="HTML",
        reply_markup=subject_courses_keyboard(courses_with_access),
    )


@router.callback_query(CourseCb.filter(F.action == "view"))
async def cb_course_view(
    callback: CallbackQuery,
    callback_data: CourseCb,
    session: AsyncSession,
    db_user: User,
) -> None:
    await callback.answer()
    course = await get_course(session, callback_data.id)
    if course is None or not course.is_active:
        await callback.message.edit_text("❌ Darslik topilmadi.")
        return

    unlocked, reason = await check_course_access(session, db_user, course)
    lessons = await list_lessons(session, course_id=course.id, active_only=True)
    tests = await list_tests(session, course_id=course.id, active_only=True)
    test_id = tests[0]["test"].id if tests else None

    if not unlocked:
        can_claim_free = (
            db_user.free_course_id is None or db_user.extra_free_course_credits > 0
        ) and not course.is_free
        topics_preview = "\n".join(
            f"  {l.order_num}. {html.escape(l.title)}" for l in lessons[:8]
        )
        if len(lessons) > 8:
            topics_preview += f"\n  ... va yana {len(lessons) - 8} ta mavzu"
        text = (
            f"🔒 <b>{html.escape(course.title)}</b>\n\n"
            f"{html.escape(course.description)}\n\n"
            f"🎬 Video darslar soni: <b>{len(lessons)} ta</b>\n"
            f"📝 Testlar soni: <b>{len(tests)} ta</b>\n\n"
            f"📋 <b>Mavzular ro‘yxati:</b>\n{topics_preview or 'Tez orada qo‘shiladi'}\n\n"
            "Ushbu darslikni ochish uchun ⭐ <b>Premium obuna</b> xarid qiling"
            + (" yoki 🎁 <b>Bepul darslik</b> sifatida tanlang!" if can_claim_free else ".")
        )
        await callback.message.edit_text(
            text,
            parse_mode="HTML",
            reply_markup=locked_course_keyboard(
                course_id=course.id,
                subject_id=course.subject_id,
                can_claim_free=can_claim_free,
            ),
        )
        return

    completed_ids = await get_completed_lesson_ids(session, db_user.id, course.id)
    c_prog = await get_course_progress(session, db_user.id, course.id)
    resume_lesson_id = (
        db_user.last_lesson_id
        if db_user.last_lesson_id and any(l.id == db_user.last_lesson_id for l in lessons)
        else None
    )

    access_badge = {
        "free_platform": "🆓 Bepul darslik",
        "claimed_free": "🎁 Sizning bepul darsligingiz",
        "referral_unlocked": "🎯 Referal orqali ochilgan",
        "premium": "⭐ Premium obuna",
    }.get(reason, "🔓 Ochiq")

    text = (
        f"📖 <b>{html.escape(course.title)}</b>\n"
        f"Holat: {access_badge}\n"
        f"📊 O‘zlashtirish: <b>{c_prog['completed_lessons']}/{c_prog['total_lessons']}</b> ({c_prog['percent']}%)\n\n"
        f"{html.escape(course.description)}\n\n"
        "👇 Kerakli mavzuni tanlang:"
    )
    kb = course_lessons_keyboard(
        course_id=course.id,
        subject_id=course.subject_id,
        lessons=lessons,
        completed_ids=completed_ids,
        has_test=test_id is not None,
        test_id=test_id,
        resume_lesson_id=resume_lesson_id,
    )
    await callback.message.edit_text(text, parse_mode="HTML", reply_markup=kb)


@router.callback_query(LessonCb.filter(F.action == "view"))
async def cb_lesson_view(
    callback: CallbackQuery,
    callback_data: LessonCb,
    session: AsyncSession,
    db_user: User,
) -> None:
    lesson = await get_lesson(session, callback_data.id)
    if lesson is None or not lesson.is_active:
        await callback.answer("❌ Dars topilmadi.", show_alert=True)
        return

    course = lesson.course
    if course is None or not course.is_active:
        await callback.answer("❌ Darslik faol emas.", show_alert=True)
        return

    # Mandatory server-side access check before delivering video content
    unlocked, _ = await check_course_access(session, db_user, course)
    if not unlocked:
        await callback.answer(
            "🔒 Bu darslik Premium obuna orqali ochiladi!", show_alert=True
        )
        return

    await callback.answer()
    await record_lesson_view(session, db_user, lesson)

    completed_ids = await get_completed_lesson_ids(session, db_user.id, course.id)
    is_completed = lesson.id in completed_ids
    prev_lesson, next_lesson = await get_lesson_neighbors(session, lesson)
    tests = await list_tests(session, course_id=course.id, active_only=True)
    test_id = tests[0]["test"].id if tests else None

    kb = lesson_player_keyboard(
        lesson_id=lesson.id,
        course_id=course.id,
        is_completed=is_completed,
        prev_lesson_id=prev_lesson.id if prev_lesson else None,
        next_lesson_id=next_lesson.id if next_lesson else None,
        test_id=test_id,
    )

    caption = (
        f"🎬 <b>{lesson.order_num}-dars. {html.escape(lesson.title)}</b>\n"
        f"📚 Darslik: {html.escape(course.title)}\n\n"
        f"{html.escape(lesson.description or 'Video darslikni diqqat bilan tomosha qiling.')}"
    )

    file_id = lesson.telegram_file_id or lesson.backup_file_id
    if file_id:
        try:
            await callback.message.answer_video(
                video=file_id,
                caption=caption,
                parse_mode="HTML",
                reply_markup=kb,
            )
            return
        except Exception as exc:
            logger.warning("Primary file_id bilan video yuborilmadi (%s): %s", lesson.id, exc)
            if lesson.backup_file_id and lesson.backup_file_id != file_id:
                try:
                    await callback.message.answer_video(
                        video=lesson.backup_file_id,
                        caption=caption,
                        parse_mode="HTML",
                        reply_markup=kb,
                    )
                    return
                except Exception as exc2:
                    logger.warning("Backup file_id ham ishlamadi (%s): %s", lesson.id, exc2)

    # Graceful fallback if admin hasn't uploaded the video file yet
    fallback_text = (
        f"{caption}\n\n"
        "<i>📹 Ushbu mavzu uchun video tez orada yuklanadi. Hozircha mavzu tavsifi bilan tanishib, darsni tugatishingiz yoki testga o‘tishingiz mumkin.</i>"
    )
    await callback.message.answer(fallback_text, parse_mode="HTML", reply_markup=kb)


@router.callback_query(LessonCb.filter(F.action == "complete"))
async def cb_lesson_complete(
    callback: CallbackQuery,
    callback_data: LessonCb,
    session: AsyncSession,
    db_user: User,
) -> None:
    lesson = await get_lesson(session, callback_data.id)
    if lesson is None or not lesson.is_active:
        await callback.answer("❌ Dars topilmadi.", show_alert=True)
        return

    unlocked, _ = await check_course_access(session, db_user, lesson.course)
    if not unlocked:
        await callback.answer("🔒 Ruxsat yo‘q.", show_alert=True)
        return

    _, newly_completed = await mark_lesson_completed(session, db_user, lesson)
    prev_lesson, next_lesson = await get_lesson_neighbors(session, lesson)
    tests = await list_tests(session, course_id=lesson.course_id, active_only=True)
    test_id = tests[0]["test"].id if tests else None

    kb = lesson_player_keyboard(
        lesson_id=lesson.id,
        course_id=lesson.course_id,
        is_completed=True,
        prev_lesson_id=prev_lesson.id if prev_lesson else None,
        next_lesson_id=next_lesson.id if next_lesson else None,
        test_id=test_id,
    )
    try:
        await callback.message.edit_reply_markup(reply_markup=kb)
    except Exception:
        pass

    if newly_completed:
        await callback.answer("✅ Ajoyib! Dars tugatilgan deb belgilandi.", show_alert=False)
    else:
        await callback.answer("✅ Bu dars allaqachon tugatilgan.", show_alert=False)
