from __future__ import annotations

from typing import Optional
from urllib.parse import quote

from aiogram.filters.callback_data import CallbackData
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup
from aiogram.utils.keyboard import InlineKeyboardBuilder


class MenuCb(CallbackData, prefix="mn"):
    target: str


class SubjectCb(CallbackData, prefix="sb"):
    id: int


class CourseCb(CallbackData, prefix="cr"):
    action: str  # view | unlock_free | test
    id: int


class LessonCb(CallbackData, prefix="ls"):
    action: str  # view | complete
    id: int


class FreeCb(CallbackData, prefix="fr"):
    action: str  # subjects | subj | course | confirm
    id: int = 0


class PayCb(CallbackData, prefix="py"):
    action: str  # methods | create | demo_ok | cancel
    provider: str = ""
    payment_id: int = 0


class TestCb(CallbackData, prefix="ts"):
    action: str  # list | start | ans | stats | back
    test_id: int = 0
    attempt_id: int = 0
    q_idx: int = 0
    opt_id: int = 0


class AdminCb(CallbackData, prefix="ad"):
    action: str  # menu | upload_new | attach | stats | export | subj | crs | les
    id: int = 0


def subjects_keyboard(subject_rows: list[dict]) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for row in subject_rows:
        subj = row["subject"]
        builder.button(
            text=f"{subj.icon} {subj.name} ({row['lessons_count']} dars)",
            callback_data=SubjectCb(id=subj.id),
        )
    builder.adjust(2)
    return builder.as_markup()


def subject_courses_keyboard(
    courses_with_access: list[dict],
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    for item in courses_with_access:
        course = item["course"]
        unlocked = item["unlocked"]
        badge = "🔓" if unlocked else "🔒"
        builder.button(
            text=f"{badge} {course.title} ({item['lessons_count']} dars)",
            callback_data=CourseCb(action="view", id=course.id),
        )
    builder.button(text="🔙 Fanlar ro‘yxati", callback_data=MenuCb(target="subjects"))
    builder.adjust(1)
    return builder.as_markup()


def course_lessons_keyboard(
    course_id: int,
    subject_id: int,
    lessons: list,
    completed_ids: set[int],
    has_test: bool,
    test_id: Optional[int],
    resume_lesson_id: Optional[int] = None,
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    if resume_lesson_id:
        builder.button(
            text="▶️ Oxirgi joydan davom ettirish",
            callback_data=LessonCb(action="view", id=resume_lesson_id),
        )
    for lesson in lessons:
        done_mark = "✅" if lesson.id in completed_ids else "🎬"
        vid_note = "" if lesson.telegram_file_id else " (matn)"
        builder.button(
            text=f"{done_mark} {lesson.order_num}. {lesson.title}{vid_note}",
            callback_data=LessonCb(action="view", id=lesson.id),
        )
    if has_test and test_id:
        builder.button(
            text="📝 Kurs testi (Bilimni tekshirish)",
            callback_data=TestCb(action="start", test_id=test_id),
        )
    builder.button(text="🔙 Fan sahifasi", callback_data=SubjectCb(id=subject_id))
    builder.adjust(1)
    return builder.as_markup()


def locked_course_keyboard(
    course_id: int,
    subject_id: int,
    can_claim_free: bool,
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(
        text="⭐ Premium obuna olish (60 000 so‘m)",
        callback_data=MenuCb(target="premium"),
    )
    if can_claim_free:
        builder.button(
            text="🎁 Bepul darslik sifatida ochish",
            callback_data=FreeCb(action="course", id=course_id),
        )
    builder.button(text="🔙 Orqaga", callback_data=SubjectCb(id=subject_id))
    builder.adjust(1)
    return builder.as_markup()


def lesson_player_keyboard(
    lesson_id: int,
    course_id: int,
    is_completed: bool,
    prev_lesson_id: Optional[int],
    next_lesson_id: Optional[int],
    test_id: Optional[int],
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    if is_completed:
        builder.row(
            InlineKeyboardButton(
                text="✅ Dars tugatilgan",
                callback_data=LessonCb(action="complete", id=lesson_id).pack(),
            )
        )
    else:
        builder.row(
            InlineKeyboardButton(
                text="✅ Darsni tugatdim",
                callback_data=LessonCb(action="complete", id=lesson_id).pack(),
            )
        )

    nav_buttons = []
    if prev_lesson_id is not None:
        nav_buttons.append(
            InlineKeyboardButton(
                text="⬅️ Oldingi dars",
                callback_data=LessonCb(action="view", id=prev_lesson_id).pack(),
            )
        )
    if next_lesson_id is not None:
        nav_buttons.append(
            InlineKeyboardButton(
                text="➡️ Keyingi dars",
                callback_data=LessonCb(action="view", id=next_lesson_id).pack(),
            )
        )
    if nav_buttons:
        builder.row(*nav_buttons)

    if test_id is not None:
        builder.row(
            InlineKeyboardButton(
                text="📝 Testga o‘tish",
                callback_data=TestCb(action="start", test_id=test_id).pack(),
            )
        )
    builder.row(
        InlineKeyboardButton(
            text="🔙 Mavzular ro‘yxati",
            callback_data=CourseCb(action="view", id=course_id).pack(),
        )
    )
    return builder.as_markup()


def premium_overview_keyboard(has_active: bool) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    btn_text = "🔄 Obunani uzaytirish (+365 kun)" if has_active else "💳 Premium sotib olish"
    builder.button(text=btn_text, callback_data=PayCb(action="methods"))
    builder.adjust(1)
    return builder.as_markup()


def payment_methods_keyboard(demo_enabled: bool) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    builder.button(text="💳 Click orqali to‘lash", callback_data=PayCb(action="create", provider="click"))
    builder.button(text="💳 Payme orqali to‘lash", callback_data=PayCb(action="create", provider="payme"))
    if demo_enabled:
        builder.button(
            text="🧪 Demo to‘lov (Test rejimi)",
            callback_data=PayCb(action="create", provider="demo"),
        )
    builder.button(text="🔙 Orqaga", callback_data=MenuCb(target="premium"))
    builder.adjust(1)
    return builder.as_markup()


def payment_checkout_keyboard(
    payment_id: int,
    provider: str,
    checkout_url: Optional[str],
    is_demo: bool,
) -> InlineKeyboardMarkup:
    builder = InlineKeyboardBuilder()
    if checkout_url:
        builder.row(
            InlineKeyboardButton(
                text=f"🌐 {provider.upper()} orqali to‘lash",
                url=checkout_url,
            )
        )
    if is_demo:
        builder.row(
            InlineKeyboardButton(
                text="✅ Demo to‘lovni tasdiqlash",
                callback_data=PayCb(action="demo_ok", provider="demo", payment_id=payment_id).pack(),
            )
        )
    builder.row(
        InlineKeyboardButton(
            text="❌ To‘lovni bekor qilish",
            callback_data=PayCb(action="cancel", provider=provider, payment_id=payment_id).pack(),
        )
    )
    return builder.as_markup()


def referral_share_keyboard(ref_link: str) -> InlineKeyboardMarkup:
    share_text = quote(
        "🎓 Zamonaviy o‘zbekcha video darsliklar va testlar platformasi! Mening havolam orqali kirib, bepul darslik oling:"
    )
    share_url = f"https://t.me/share/url?url={quote(ref_link)}&text={share_text}"
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="📤 Do‘stlarga ulashish", url=share_url))
    return builder.as_markup()
