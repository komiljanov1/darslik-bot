from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.assessment import AnswerOption, Question, Test
from app.models.billing import Payment, Subscription
from app.models.content import Course, Lesson, Subject
from app.models.referral import Referral, ReferralReward
from app.models.user import User
from app.services.content_service import export_video_file_ids
from app.services.utils import utcnow


async def create_json_backup(session: AsyncSession) -> dict[str, Any]:
    """Create a portable JSON snapshot of critical platform data and Telegram file_ids."""
    backup_dir = Path(settings.BACKUP_DIR)
    backup_dir.mkdir(parents=True, exist_ok=True)

    subjects = list((await session.execute(select(Subject))).scalars().all())
    courses = list((await session.execute(select(Course))).scalars().all())
    lessons = list((await session.execute(select(Lesson))).scalars().all())
    tests = list((await session.execute(select(Test))).scalars().all())
    questions = list((await session.execute(select(Question))).scalars().all())
    options = list((await session.execute(select(AnswerOption))).scalars().all())
    users = list((await session.execute(select(User))).scalars().all())
    subs = list((await session.execute(select(Subscription))).scalars().all())
    payments = list((await session.execute(select(Payment))).scalars().all())
    referrals = list((await session.execute(select(Referral))).scalars().all())
    rewards = list((await session.execute(select(ReferralReward))).scalars().all())
    video_file_ids = [item.model_dump() for item in await export_video_file_ids(session)]

    ts = utcnow().strftime("%Y%m%d_%H%M%S")
    filename = f"edu_backup_{ts}.json"
    filepath = backup_dir / filename

    payload = {
        "generated_at": utcnow().isoformat(),
        "counts": {
            "subjects": len(subjects),
            "courses": len(courses),
            "lessons": len(lessons),
            "tests": len(tests),
            "questions": len(questions),
            "users": len(users),
            "subscriptions": len(subs),
            "payments": len(payments),
            "referrals": len(referrals),
            "referral_rewards": len(rewards),
        },
        "video_file_ids": video_file_ids,
        "subjects": [
            {"id": s.id, "name": s.name, "slug": s.slug, "icon": s.icon}
            for s in subjects
        ],
        "courses": [
            {"id": c.id, "subject_id": c.subject_id, "title": c.title, "slug": c.slug, "is_free": c.is_free}
            for c in courses
        ],
        "lessons": [
            {
                "id": l.id,
                "course_id": l.course_id,
                "title": l.title,
                "order_num": l.order_num,
                "telegram_file_id": l.telegram_file_id,
                "telegram_file_unique_id": l.telegram_file_unique_id,
                "backup_file_id": l.backup_file_id,
            }
            for l in lessons
        ],
        "tests_count": len(tests),
        "options_count": len(options),
    }

    filepath.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return {
        "filename": filename,
        "filepath": str(filepath),
        "size_bytes": filepath.stat().st_size,
        "counts": payload["counts"],
    }


def list_backup_files() -> list[dict[str, Any]]:
    backup_dir = Path(settings.BACKUP_DIR)
    if not backup_dir.exists():
        return []
    files = []
    for p in sorted(backup_dir.glob("*.json"), reverse=True):
        stat = p.stat()
        files.append(
            {
                "filename": p.name,
                "size_bytes": stat.st_size,
                "modified_at": stat.st_mtime,
            }
        )
    return files
