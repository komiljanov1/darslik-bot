from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from aiogram.filters import CommandObject
from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.base import StorageKey
from aiogram.fsm.storage.memory import MemoryStorage
from sqlalchemy.ext.asyncio import AsyncSession

from sqlalchemy import select
from app.bot.handlers.admin_upload import cmd_admin, msg_admin_receive_video
from app.bot.handlers.free_course import show_free_course_menu
from app.bot.handlers.premium import show_premium_menu
from app.bot.handlers.profile import show_user_profile
from app.bot.handlers.progress import show_learning_progress
from app.bot.handlers.referral import show_referral_menu
from app.bot.handlers.start import WELCOME_TEXT, cmd_help, cmd_start
from app.bot.handlers.subjects import cb_lesson_complete, cb_lesson_view, show_subjects
from app.bot.handlers.tests import show_tests_menu
from app.bot.keyboards.inline import LessonCb
from app.core.config import settings
from app.models.content import Course, Lesson
from app.services.user_service import claim_free_course, get_or_create_user


def _make_message(user_id: int = 555111, text: str = "/start") -> SimpleNamespace:
    bot = SimpleNamespace(
        send_message=AsyncMock(),
        get_me=AsyncMock(return_value=SimpleNamespace(username="test_edu_bot")),
    )
    return SimpleNamespace(
        text=text,
        from_user=SimpleNamespace(id=user_id, first_name="Test", last_name="User", username="testu"),
        chat=SimpleNamespace(id=user_id),
        bot=bot,
        answer=AsyncMock(),
        answer_video=AsyncMock(),
    )


@pytest.mark.asyncio
async def test_all_main_menu_bot_handlers(db_session: AsyncSession) -> None:
    storage = MemoryStorage()
    state = FSMContext(
        storage=storage,
        key=StorageKey(bot_id=1, chat_id=555111, user_id=555111),
    )

    user, is_new = await get_or_create_user(db_session, 555111, "Test User", "testu")

    # 1. /start
    msg_start = _make_message(555111, "/start")
    await cmd_start(
        message=msg_start,
        command=CommandObject(prefix="/", command="start", args=None),
        state=state,
        session=db_session,
        db_user=user,
        is_new_user=is_new,
    )
    msg_start.answer.assert_awaited_once()
    assert msg_start.answer.call_args.args[0] == WELCOME_TEXT

    # 2. Fanlar
    msg_subj = _make_message(555111, "📚 Fanlar")
    await show_subjects(msg_subj, db_session)
    assert "FANLAR KATALOGI" in msg_subj.answer.call_args.args[0]

    # 3. Bepul darslik
    msg_free = _make_message(555111, "🎁 Bepul darslik")
    await show_free_course_menu(msg_free, db_session, user)
    assert "BEPUL DARSLIK" in msg_free.answer.call_args.args[0]

    # 4. Premium obuna
    msg_prem = _make_message(555111, "⭐ Premium obuna")
    await show_premium_menu(msg_prem, db_session, user)
    assert "60 000 so‘m" in msg_prem.answer.call_args.args[0]

    # 5. O'qish jarayonim
    msg_prog = _make_message(555111, "📈 O‘qish jarayonim")
    await show_learning_progress(msg_prog, db_session, user)
    assert "MENING O‘QISH JARAYONIM" in msg_prog.answer.call_args.args[0]

    # 6. Testlar
    msg_tst = _make_message(555111, "📝 Testlar")
    await show_tests_menu(msg_tst, db_session, user)
    assert "TESTLAR BO‘LIMI" in msg_tst.answer.call_args.args[0]

    # 7. Referal tizimi
    msg_ref = _make_message(555111, "🎯 Referal tizimi")
    await show_referral_menu(msg_ref, db_session, user)
    assert "ref_555111" in msg_ref.answer.call_args.args[0]

    # 8. Mening profilim
    msg_prof = _make_message(555111, "👤 Mening profilim")
    await show_user_profile(msg_prof, db_session, user)
    assert "555111" in msg_prof.answer.call_args.args[0]

    # 9. Yordam
    msg_help = _make_message(555111, "💬 Yordam")
    await cmd_help(msg_help)
    assert "YORDAM" in msg_help.answer.call_args.args[0]

    # 10. Non-admin /admin rejected
    msg_adm = _make_message(555111, "/admin")
    await cmd_admin(msg_adm, state, db_session)
    assert "administrator huquqi mavjud emas" in msg_adm.answer.call_args.args[0]


@pytest.mark.asyncio
async def test_video_playback_access_completion_and_admin_upload(
    db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "ADMIN_TELEGRAM_IDS", "999000")
    storage = MemoryStorage()
    admin_state = FSMContext(
        storage=storage,
        key=StorageKey(bot_id=1, chat_id=999000, user_id=999000),
    )

    admin_user, _ = await get_or_create_user(db_session, 999000, "Admin", "adm")
    student, _ = await get_or_create_user(db_session, 666222, "Student", "stu")

    course = (
        await db_session.execute(select(Course).order_by(Course.id.asc()).limit(1))
    ).scalar_one()
    lesson = (
        await db_session.execute(
            select(Lesson)
            .where(Lesson.course_id == course.id)
            .order_by(Lesson.order_num.asc())
            .limit(1)
        )
    ).scalar_one()

    # Admin attaches video file_id via Telegram upload handler
    await admin_state.update_data(mode="attach", lesson_id=lesson.id, course_id=course.id)
    upload_msg = SimpleNamespace(
        from_user=SimpleNamespace(id=999000),
        chat=SimpleNamespace(id=999000),
        message_id=42,
        video=SimpleNamespace(
            file_id="BAAC_UPLOADED_VIDEO_ID",
            file_unique_id="UNIQ_123",
            duration=180,
        ),
        bot=SimpleNamespace(copy_message=AsyncMock()),
        answer=AsyncMock(),
    )
    await msg_admin_receive_video(upload_msg, admin_state, db_session, admin_user)
    assert "muvaffaqiyatli saqlandi" in upload_msg.answer.call_args.args[0]

    # Locked student cannot view lesson
    cb_locked = SimpleNamespace(
        answer=AsyncMock(),
        message=SimpleNamespace(
            answer=AsyncMock(),
            answer_video=AsyncMock(),
            edit_reply_markup=AsyncMock(),
        ),
    )
    await cb_lesson_view(cb_locked, LessonCb(action="view", id=lesson.id), db_session, student)
    cb_locked.answer.assert_awaited_once()
    assert "Premium" in cb_locked.answer.call_args.args[0]
    cb_locked.message.answer_video.assert_not_awaited()

    # Student claims this course as free -> now video is sent via file_id and completion works!
    ok, _ = await claim_free_course(db_session, student.id, course.id)
    assert ok is True

    cb_open = SimpleNamespace(
        answer=AsyncMock(),
        message=SimpleNamespace(
            answer=AsyncMock(),
            answer_video=AsyncMock(),
            edit_reply_markup=AsyncMock(),
        ),
    )
    await cb_lesson_view(cb_open, LessonCb(action="view", id=lesson.id), db_session, student)
    cb_open.message.answer_video.assert_awaited_once()
    assert cb_open.message.answer_video.call_args.kwargs["video"] == "BAAC_UPLOADED_VIDEO_ID"

    await cb_lesson_complete(cb_open, LessonCb(action="complete", id=lesson.id), db_session, student)
    assert "tugatilgan" in cb_open.answer.call_args.args[0]
