from __future__ import annotations

import html

from aiogram import F, Router
from aiogram.types import CallbackQuery, Message
from aiogram.utils.keyboard import InlineKeyboardBuilder
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot.keyboards.inline import CourseCb, MenuCb, TestCb
from app.bot.keyboards.reply import MENU_TESTS
from app.models.assessment import TestAttempt
from app.models.user import User
from app.services.test_service import (
    finalize_test_attempt,
    get_test,
    get_test_questions,
    get_user_test_statistics,
    list_tests,
    start_test_attempt,
    submit_answer,
)
from app.services.user_service import check_course_access

router = Router(name="tests")


def _build_question_view(
    test_title: str,
    test_id: int,
    attempt_id: int,
    questions: list,
    q_idx: int,
) -> tuple[str, object]:
    q = questions[q_idx]
    total = len(questions)
    lines = [
        f"📝 <b>{html.escape(test_title)}</b>",
        f"Savol: <b>{q_idx + 1} / {total}</b>\n",
        f"❓ <b>{html.escape(q.question_text)}</b>\n",
    ]
    builder = InlineKeyboardBuilder()
    for opt in sorted(q.options, key=lambda o: o.option_label):
        lines.append(f"<b>{opt.option_label})</b> {html.escape(opt.option_text)}")
        short = opt.option_text if len(opt.option_text) <= 28 else opt.option_text[:25] + "..."
        builder.button(
            text=f"{opt.option_label}) {short}",
            callback_data=TestCb(
                action="ans",
                test_id=test_id,
                attempt_id=attempt_id,
                q_idx=q_idx,
                opt_id=opt.id,
            ),
        )
    builder.adjust(1)
    return "\n".join(lines), builder.as_markup()


async def _send_tests_catalog(
    target: Message | CallbackQuery, session: AsyncSession, db_user: User
) -> None:
    test_rows = await list_tests(session, active_only=True)
    builder = InlineKeyboardBuilder()

    lines = ["📝 <b>TESTLAR BO‘LIMI</b>\n"]
    if not test_rows:
        lines.append("Hozircha faol testlar mavjud emas.")
    else:
        lines.append("Bilimingizni tekshirish uchun testni tanlang:\n")
        for row in test_rows:
            t = row["test"]
            if row["questions_count"] == 0:
                continue
            unlocked, _ = await check_course_access(session, db_user, t.course)
            icon = "📝" if unlocked else "🔒"
            builder.button(
                text=f"{icon} {row['subject_name']} ({row['questions_count']} savol)",
                callback_data=TestCb(action="start", test_id=t.id),
            )
    builder.button(text="📊 Mening test statistikam", callback_data=TestCb(action="stats"))
    builder.adjust(1)

    text = "\n".join(lines)
    if isinstance(target, CallbackQuery):
        await target.message.edit_text(text, parse_mode="HTML", reply_markup=builder.as_markup())
    else:
        await target.answer(text, parse_mode="HTML", reply_markup=builder.as_markup())


@router.message(F.text == MENU_TESTS)
async def show_tests_menu(
    message: Message, session: AsyncSession, db_user: User
) -> None:
    await _send_tests_catalog(message, session, db_user)


@router.callback_query(TestCb.filter(F.action == "list"))
async def cb_tests_list(
    callback: CallbackQuery, session: AsyncSession, db_user: User
) -> None:
    await callback.answer()
    await _send_tests_catalog(callback, session, db_user)


@router.callback_query(TestCb.filter(F.action == "stats"))
async def cb_test_stats(
    callback: CallbackQuery, session: AsyncSession, db_user: User
) -> None:
    await callback.answer()
    stats = await get_user_test_statistics(session, db_user.id)

    lines = [
        "📊 <b>TESTLAR BO‘YICHA STATISTIKAM</b>\n",
        f"• Jami ishlangan testlar: <b>{stats['total_attempts']} ta</b>",
        f"• Eng yuqori natija: <b>{stats['best_score']}%</b>",
        f"• O‘rtacha natija: <b>{stats['average_score']}%</b>",
    ]
    if stats["subject_stats"]:
        lines.append("\n📚 <b>Fanlar bo‘yicha natijalar:</b>")
        for item in stats["subject_stats"]:
            lines.append(
                f"• {html.escape(item['subject_name'])}: o‘rtacha <b>{item['average_score']}%</b> "
                f"(eng yuqori: {item['best_score']}%, {item['attempts_count']} marta)"
            )

    builder = InlineKeyboardBuilder()
    builder.button(text="📝 Testlar ro‘yxati", callback_data=TestCb(action="list"))
    builder.adjust(1)
    await callback.message.edit_text(
        "\n".join(lines), parse_mode="HTML", reply_markup=builder.as_markup()
    )


@router.callback_query(TestCb.filter(F.action == "start"))
async def cb_test_start(
    callback: CallbackQuery,
    callback_data: TestCb,
    session: AsyncSession,
    db_user: User,
) -> None:
    test = await get_test(session, callback_data.test_id)
    if test is None or not test.is_active:
        await callback.answer("❌ Test topilmadi.", show_alert=True)
        return

    unlocked, _ = await check_course_access(session, db_user, test.course)
    if not unlocked:
        await callback.answer(
            "🔒 Bu test faqat Premium obuna yoki bepul tanlangan darslik foydalanuvchilari uchun ochiq!",
            show_alert=True,
        )
        return

    attempt, questions = await start_test_attempt(session, db_user.id, test.id)
    if attempt is None or not questions:
        await callback.answer("⚠️ Bu testda hali savollar mavjud emas.", show_alert=True)
        return

    await callback.answer()
    text, kb = _build_question_view(test.title, test.id, attempt.id, questions, 0)
    await callback.message.answer(text, parse_mode="HTML", reply_markup=kb)


@router.callback_query(TestCb.filter(F.action == "ans"))
async def cb_test_answer(
    callback: CallbackQuery,
    callback_data: TestCb,
    session: AsyncSession,
    db_user: User,
) -> None:
    att_res = await session.execute(
        select(TestAttempt).where(
            TestAttempt.id == callback_data.attempt_id,
            TestAttempt.user_id == db_user.id,
        )
    )
    attempt = att_res.scalar_one_or_none()
    if attempt is None or attempt.status != "in_progress":
        await callback.answer("⚠️ Bu test urinishi yakunlangan.", show_alert=True)
        return

    test = await get_test(session, attempt.test_id)
    if test is None:
        await callback.answer("❌ Test topilmadi.", show_alert=True)
        return

    questions = await get_test_questions(session, test.id)
    if callback_data.q_idx >= len(questions):
        await callback.answer("❌ Noto‘g‘ri savol indeksi.", show_alert=True)
        return

    current_q = questions[callback_data.q_idx]
    ans = await submit_answer(
        session,
        attempt_id=attempt.id,
        question_id=current_q.id,
        selected_option_id=callback_data.opt_id,
    )
    if ans is None:
        await callback.answer("❌ Variant topilmadi.", show_alert=True)
        return

    await callback.answer()
    next_idx = callback_data.q_idx + 1
    if next_idx < len(questions):
        text, kb = _build_question_view(
            test.title, test.id, attempt.id, questions, next_idx
        )
        await callback.message.edit_text(text, parse_mode="HTML", reply_markup=kb)
        return

    # Finalize attempt and display full results + answer review
    result = await finalize_test_attempt(session, attempt.id)
    if result is None:
        return

    summary_lines = [
        "📝 <b>TEST YAKUNLANDI!</b>\n",
        f"📚 Test: <b>{html.escape(test.title)}</b>\n",
        f"Jami savollar: <b>{result['total_questions']} ta.</b>",
        f"To‘g‘ri javoblar: <b>{result['correct_answers']} ta.</b>",
        f"Noto‘g‘ri javoblar: <b>{result['wrong_answers']} ta.</b>",
        f"Natija: <b>{result['score_percent']}%</b>",
    ]
    if result["score_percent"] >= test.pass_percentage:
        summary_lines.append("\n🎉 Tabriklaymiz! Siz testdan muvaffaqiyatli o‘tdingiz!")
    else:
        summary_lines.append(
            f"\n💪 O‘tish bali {test.pass_percentage}%. Mavzularni takrorlab yana urinib ko‘ring!"
        )

    review_lines = ["\n📋 <b>Savollar tahlili:</b>"]
    for item in result["review_items"]:
        mark = "✅" if item["is_correct"] else "❌"
        review_lines.append(
            f"\n{mark} <b>{item['index']}. {html.escape(item['question_text'])}</b>\n"
            f"   Sizning javobingiz: {item['selected_label']}) {html.escape(item['selected_text'])}\n"
            f"   To‘g‘ri javob: <b>{item['correct_label']}) {html.escape(item['correct_text'])}</b>"
        )
        if item["explanation"]:
            review_lines.append(f"   💡 <i>{html.escape(item['explanation'])}</i>")

    builder = InlineKeyboardBuilder()
    builder.button(
        text="🔄 Qayta test ishlash",
        callback_data=TestCb(action="start", test_id=test.id),
    )
    builder.button(text="📊 Test statistikam", callback_data=TestCb(action="stats"))
    builder.button(
        text="📖 Darslikka qaytish",
        callback_data=CourseCb(action="view", id=test.course_id),
    )
    builder.adjust(1)

    full_text = "\n".join(summary_lines + review_lines)
    if len(full_text) <= 3900:
        await callback.message.edit_text(
            full_text, parse_mode="HTML", reply_markup=builder.as_markup()
        )
    else:
        await callback.message.edit_text(
            "\n".join(summary_lines),
            parse_mode="HTML",
            reply_markup=builder.as_markup(),
        )
        chunk = ""
        for part in review_lines:
            if len(chunk) + len(part) + 2 > 3800:
                await callback.message.answer(chunk, parse_mode="HTML")
                chunk = part
            else:
                chunk += ("\n" if chunk else "") + part
        if chunk:
            await callback.message.answer(chunk, parse_mode="HTML")
