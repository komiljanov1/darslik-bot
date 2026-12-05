from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.content import Course, Lesson, Subject
from app.models.progress import LessonProgress
from app.models.user import User
from app.services.utils import utcnow


async def record_lesson_view(
    session: AsyncSession, user: User, lesson: Lesson
) -> LessonProgress:
    now = utcnow()
    res = await session.execute(
        select(LessonProgress).where(
            LessonProgress.user_id == user.id,
            LessonProgress.lesson_id == lesson.id,
        )
    )
    progress = res.scalar_one_or_none()
    if progress is None:
        progress = LessonProgress(
            user_id=user.id,
            lesson_id=lesson.id,
            course_id=lesson.course_id,
            is_completed=False,
            started_at=now,
            last_watched_at=now,
        )
        session.add(progress)
    else:
        progress.last_watched_at = now

    user.last_lesson_id = lesson.id
    user.last_activity_at = now
    await session.flush()
    return progress


async def mark_lesson_completed(
    session: AsyncSession, user: User, lesson: Lesson
) -> tuple[LessonProgress, bool]:
    now = utcnow()
    res = await session.execute(
        select(LessonProgress).where(
            LessonProgress.user_id == user.id,
            LessonProgress.lesson_id == lesson.id,
        )
    )
    progress = res.scalar_one_or_none()
    newly_completed = False
    if progress is None:
        progress = LessonProgress(
            user_id=user.id,
            lesson_id=lesson.id,
            course_id=lesson.course_id,
            is_completed=True,
            started_at=now,
            completed_at=now,
            last_watched_at=now,
        )
        session.add(progress)
        newly_completed = True
    else:
        if not progress.is_completed:
            progress.is_completed = True
            progress.completed_at = now
            newly_completed = True
        progress.last_watched_at = now

    user.last_lesson_id = lesson.id
    user.last_activity_at = now
    await session.flush()
    return progress, newly_completed


async def get_completed_lesson_ids(
    session: AsyncSession, user_id: int, course_id: int | None = None
) -> set[int]:
    stmt = select(LessonProgress.lesson_id).where(
        LessonProgress.user_id == user_id,
        LessonProgress.is_completed.is_(True),
    )
    if course_id is not None:
        stmt = stmt.where(LessonProgress.course_id == course_id)
    res = await session.execute(stmt)
    return set(res.scalars().all())


async def get_course_progress(
    session: AsyncSession, user_id: int, course_id: int
) -> dict:
    total_res = await session.execute(
        select(func.count(Lesson.id)).where(
            Lesson.course_id == course_id,
            Lesson.is_active.is_(True),
        )
    )
    total_lessons = total_res.scalar_one() or 0

    completed_res = await session.execute(
        select(func.count(LessonProgress.id))
        .join(Lesson, LessonProgress.lesson_id == Lesson.id)
        .where(
            LessonProgress.user_id == user_id,
            LessonProgress.course_id == course_id,
            LessonProgress.is_completed.is_(True),
            Lesson.is_active.is_(True),
        )
    )
    completed_lessons = completed_res.scalar_one() or 0
    percent = (
        round((completed_lessons / total_lessons) * 100.0, 1)
        if total_lessons > 0
        else 0.0
    )
    return {
        "course_id": course_id,
        "total_lessons": total_lessons,
        "completed_lessons": completed_lessons,
        "incomplete_lessons": max(0, total_lessons - completed_lessons),
        "percent": percent,
    }


async def get_user_learning_overview(session: AsyncSession, user: User) -> dict:
    """Compute real learning progress per subject, per course, and totals."""
    started_courses_res = await session.execute(
        select(LessonProgress.course_id)
        .where(LessonProgress.user_id == user.id)
        .distinct()
    )
    started_course_ids = set(started_courses_res.scalars().all())
    if user.free_course_id is not None:
        started_course_ids.add(user.free_course_id)

    if not started_course_ids:
        return {
            "subjects": [],
            "courses": [],
            "completed_lessons": 0,
            "incomplete_lessons": 0,
            "started_subjects_count": 0,
            "started_courses_count": 0,
            "overall_percent": 0.0,
            "last_lesson": user.last_lesson,
            "last_activity_at": user.last_activity_at,
        }

    courses_res = await session.execute(
        select(Course)
        .join(Subject, Course.subject_id == Subject.id)
        .where(Course.id.in_(started_course_ids), Course.is_active.is_(True))
        .order_by(Subject.sort_order.asc(), Course.sort_order.asc())
    )
    started_courses = list(courses_res.scalars().all())

    subject_map: dict[int, dict] = {}
    course_items: list[dict] = []
    total_completed = 0
    total_in_started_courses = 0

    for course in started_courses:
        c_prog = await get_course_progress(session, user.id, course.id)
        if c_prog["total_lessons"] == 0:
            continue

        total_completed += c_prog["completed_lessons"]
        total_in_started_courses += c_prog["total_lessons"]

        subj = course.subject
        subj_name = subj.name if subj else "Fan"
        subj_icon = subj.icon if subj else "📚"
        subj_id = course.subject_id

        course_items.append(
            {
                "course_id": course.id,
                "course_title": course.title,
                "subject_name": subj_name,
                **c_prog,
            }
        )

        if subj_id not in subject_map:
            subject_map[subj_id] = {
                "subject_id": subj_id,
                "subject_name": subj_name,
                "icon": subj_icon,
                "completed_lessons": 0,
                "total_lessons": 0,
            }
        subject_map[subj_id]["completed_lessons"] += c_prog["completed_lessons"]
        subject_map[subj_id]["total_lessons"] += c_prog["total_lessons"]

    subject_items: list[dict] = []
    for item in subject_map.values():
        tot = item["total_lessons"]
        comp = item["completed_lessons"]
        pct = round((comp / tot) * 100.0, 1) if tot > 0 else 0.0
        subject_items.append(
            {
                **item,
                "incomplete_lessons": max(0, tot - comp),
                "percent": pct,
            }
        )

    overall_percent = (
        round((total_completed / total_in_started_courses) * 100.0, 1)
        if total_in_started_courses > 0
        else 0.0
    )

    return {
        "subjects": subject_items,
        "courses": course_items,
        "completed_lessons": total_completed,
        "incomplete_lessons": max(0, total_in_started_courses - total_completed),
        "started_subjects_count": len(subject_items),
        "started_courses_count": len(course_items),
        "overall_percent": overall_percent,
        "last_lesson": user.last_lesson,
        "last_activity_at": user.last_activity_at,
    }
