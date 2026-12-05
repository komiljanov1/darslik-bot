from __future__ import annotations

from aiogram.types import KeyboardButton, ReplyKeyboardMarkup
from aiogram.utils.keyboard import ReplyKeyboardBuilder

MENU_SUBJECTS = "📚 Fanlar"
MENU_FREE_COURSE = "🎁 Bepul darslik"
MENU_PREMIUM = "⭐ Premium obuna"
MENU_PROGRESS = "📈 O‘qish jarayonim"
MENU_TESTS = "📝 Testlar"
MENU_REFERRAL = "🎯 Referal tizimi"
MENU_PROFILE = "👤 Mening profilim"
MENU_HELP = "💬 Yordam"


def main_menu_keyboard() -> ReplyKeyboardMarkup:
    builder = ReplyKeyboardBuilder()
    builder.row(
        KeyboardButton(text=MENU_SUBJECTS),
        KeyboardButton(text=MENU_FREE_COURSE),
    )
    builder.row(
        KeyboardButton(text=MENU_PREMIUM),
        KeyboardButton(text=MENU_PROGRESS),
    )
    builder.row(
        KeyboardButton(text=MENU_TESTS),
        KeyboardButton(text=MENU_REFERRAL),
    )
    builder.row(
        KeyboardButton(text=MENU_PROFILE),
        KeyboardButton(text=MENU_HELP),
    )
    return builder.as_markup(resize_keyboard=True, is_persistent=True)


def cancel_keyboard() -> ReplyKeyboardMarkup:
    builder = ReplyKeyboardBuilder()
    builder.row(KeyboardButton(text="❌ Bekor qilish"))
    return builder.as_markup(resize_keyboard=True, one_time_keyboard=True)
