from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

try:
    TASHKENT_TZ: timezone | ZoneInfo = ZoneInfo("Asia/Tashkent")
except ZoneInfoNotFoundError:
    TASHKENT_TZ = timezone(timedelta(hours=5))


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def ensure_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def format_dt_uz(dt: datetime | None, include_time: bool = True) -> str:
    aware = ensure_utc(dt)
    if aware is None:
        return "—"
    local = aware.astimezone(TASHKENT_TZ)
    return local.strftime("%d.%m.%Y %H:%M" if include_time else "%d.%m.%Y")


def format_uzs(amount: int) -> str:
    return f"{amount:,}".replace(",", " ") + " so‘m"


def slugify_uz(text: str) -> str:
    normalized = text.strip().lower()
    replacements = {
        "o‘": "o",
        "o'": "o",
        "o`": "o",
        "g‘": "g",
        "g'": "g",
        "g`": "g",
        "sh": "sh",
        "ch": "ch",
        "ў": "o",
        "қ": "q",
        "ғ": "g",
        "ҳ": "h",
    }
    for src, dst in replacements.items():
        normalized = normalized.replace(src, dst)
    slug = re.sub(r"[^a-z0-9]+", "-", normalized).strip("-")
    return slug or "item"


def progress_bar(percent: float, length: int = 10) -> str:
    clamped = max(0.0, min(100.0, percent))
    filled = round((clamped / 100.0) * length)
    return "🟩" * filled + "⬜" * (length - filled)
