from __future__ import annotations

from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.assessment import Test
from app.models.content import Course, Lesson, Subject
from app.schemas.content import (
    CourseCreate,
    CourseUpdate,
    LessonCreate,
    LessonReorderItem,
    LessonUpdate,
    SubjectCreate,
    SubjectUpdate,
    VideoFileIdBackupItem,
)
from app.services.utils import slugify_uz, utcnow


async def _unique_subject_slug(
    session: AsyncSession, base_text: str, exclude_id: int | None = None
) -> str:
    base = slugify_uz(base_text)
    candidate = base
    suffix = 2
    while True:
        stmt = select(Subject.id).where(Subject.slug == candidate)
        if exclude_id is not None:
            stmt = stmt.where(Subject.id != exclude_id)
        if (await session.execute(stmt)).scalar_one_or_none() is None:
            return candidate
        candidate = f"{base}-{suffix}"
        suffix += 1


async def _unique_course_slug(
    session: AsyncSession, base_text: str, exclude_id: int | None = None
) -> str:
    base = slugify_uz(base_text)
    candidate = base
    suffix = 2
    while True:
        stmt = select(Course.id).where(Course.slug == candidate)
        if exclude_id is not None:
            stmt = stmt.where(Course.id != exclude_id)
        if (await session.execute(stmt)).scalar_one_or_none() is None:
            return candidate
        candidate = f"{base}-{suffix}"
        suffix += 1


async def list_subjects(
    session: AsyncSession, active_only: bool = True
) -> list[dict]:
    stmt = select(Subject).order_by(Subject.sort_order.asc(), Subject.id.asc())
    if active_only:
        stmt = stmt.where(Subject.is_active.is_(True))
    subjects = list((await session.execute(stmt)).scalars().all())

    results: list[dict] = []
    for subj in subjects:
        course_stmt = select(func.count(Course.id)).where(Course.subject_id == subj.id)
        lesson_stmt = (
            select(func.count(Lesson.id))
            .join(Course, Lesson.course_id == Course.id)
            .where(Course.subject_id == subj.id)
        )
        if active_only:
            course_stmt = course_stmt.where(Course.is_active.is_(True))
            lesson_stmt = lesson_stmt.where(Course.is_active.is_(True), Lesson.is_active.is_(True))
        courses_count = (await session.execute(course_stmt)).scalar_one() or 0
        lessons_count = (await session.execute(lesson_stmt)).scalar_one() or 0
        results.append(
            {
                "subject": subj,
                "courses_count": courses_count,
                "lessons_count": lessons_count,
            }
        )
    return results


async def get_subject(session: AsyncSession, subject_id: int) -> Optional[Subject]:
    res = await session.execute(select(Subject).where(Subject.id == subject_id))
    return res.scalar_one_or_none()


async def create_subject(session: AsyncSession, data: SubjectCreate) -> Subject:
    slug = await _unique_subject_slug(session, data.slug or data.name)
    subj = Subject(
        name=data.name.strip(),
        slug=slug,
        icon=data.icon.strip() or "📚",
        description=data.description.strip(),
        image_url=data.image_url,
        sort_order=data.sort_order,
        is_active=data.is_active,
    )
    session.add(subj)
    await session.flush()
    return subj


async def update_subject(
    session: AsyncSession, subject_id: int, data: SubjectUpdate
) -> Optional[Subject]:
    subj = await get_subject(session, subject_id)
    if subj is None:
        return None
    if data.name is not None:
        subj.name = data.name.strip()
    if data.slug is not None:
        subj.slug = await _unique_subject_slug(session, data.slug, exclude_id=subject_id)
    if data.icon is not None:
        subj.icon = data.icon.strip() or "📚"
    if data.description is not None:
        subj.description = data.description.strip()
    if data.image_url is not None:
        subj.image_url = data.image_url or None
    if data.sort_order is not None:
        subj.sort_order = data.sort_order
    if data.is_active is not None:
        subj.is_active = data.is_active
    subj.updated_at = utcnow()
    await session.flush()
    return subj


async def delete_subject(session: AsyncSession, subject_id: int) -> bool:
    subj = await get_subject(session, subject_id)
    if subj is None:
        return False
    await session.delete(subj)
    await session.flush()
    return True


async def list_courses(
    session: AsyncSession,
    subject_id: Optional[int] = None,
    active_only: bool = True,
) -> list[dict]:
    stmt = (
        select(Course)
        .join(Subject, Course.subject_id == Subject.id)
        .order_by(Subject.sort_order.asc(), Course.sort_order.asc(), Course.id.asc())
    )
    if subject_id is not None:
        stmt = stmt.where(Course.subject_id == subject_id)
    if active_only:
        stmt = stmt.where(Course.is_active.is_(True), Subject.is_active.is_(True))

    courses = list((await session.execute(stmt)).scalars().all())
    items: list[dict] = []
    for c in courses:
        l_stmt = select(func.count(Lesson.id)).where(Lesson.course_id == c.id)
        t_stmt = select(func.count(Test.id)).where(Test.course_id == c.id)
        if active_only:
            l_stmt = l_stmt.where(Lesson.is_active.is_(True))
            t_stmt = t_stmt.where(Test.is_active.is_(True))
        lessons_count = (await session.execute(l_stmt)).scalar_one() or 0
        tests_count = (await session.execute(t_stmt)).scalar_one() or 0
        items.append(
            {
                "course": c,
                "subject_name": c.subject.name if c.subject else "",
                "lessons_count": lessons_count,
                "tests_count": tests_count,
            }
        )
    return items


async def get_course(session: AsyncSession, course_id: int) -> Optional[Course]:
    res = await session.execute(select(Course).where(Course.id == course_id))
    return res.scalar_one_or_none()


async def create_course(session: AsyncSession, data: CourseCreate) -> Course:
    slug = await _unique_course_slug(session, data.slug or data.title)
    course = Course(
        subject_id=data.subject_id,
        title=data.title.strip(),
        slug=slug,
        description=data.description.strip(),
        is_free=data.is_free,
        sort_order=data.sort_order,
        is_active=data.is_active,
    )
    session.add(course)
    await session.flush()
    return course


async def update_course(
    session: AsyncSession, course_id: int, data: CourseUpdate
) -> Optional[Course]:
    course = await get_course(session, course_id)
    if course is None:
        return None
    if data.subject_id is not None:
        course.subject_id = data.subject_id
    if data.title is not None:
        course.title = data.title.strip()
    if data.slug is not None:
        course.slug = await _unique_course_slug(session, data.slug, exclude_id=course_id)
    if data.description is not None:
        course.description = data.description.strip()
    if data.is_free is not None:
        course.is_free = data.is_free
    if data.sort_order is not None:
        course.sort_order = data.sort_order
    if data.is_active is not None:
        course.is_active = data.is_active
    course.updated_at = utcnow()
    await session.flush()
    return course


async def delete_course(session: AsyncSession, course_id: int) -> bool:
    course = await get_course(session, course_id)
    if course is None:
        return False
    await session.delete(course)
    await session.flush()
    return True


async def list_lessons(
    session: AsyncSession,
    course_id: Optional[int] = None,
    active_only: bool = True,
) -> list[Lesson]:
    stmt = (
        select(Lesson)
        .join(Course, Lesson.course_id == Course.id)
        .order_by(Lesson.course_id.asc(), Lesson.order_num.asc(), Lesson.id.asc())
    )
    if course_id is not None:
        stmt = stmt.where(Lesson.course_id == course_id)
    if active_only:
        stmt = stmt.where(Lesson.is_active.is_(True))
    return list((await session.execute(stmt)).scalars().all())


async def get_lesson(session: AsyncSession, lesson_id: int) -> Optional[Lesson]:
    res = await session.execute(select(Lesson).where(Lesson.id == lesson_id))
    return res.scalar_one_or_none()


async def get_lesson_neighbors(
    session: AsyncSession, lesson: Lesson
) -> tuple[Optional[Lesson], Optional[Lesson]]:
    lessons = await list_lessons(session, course_id=lesson.course_id, active_only=True)
    idx = next((i for i, item in enumerate(lessons) if item.id == lesson.id), None)
    if idx is None:
        return None, None
    prev_lesson = lessons[idx - 1] if idx > 0 else None
    next_lesson = lessons[idx + 1] if idx + 1 < len(lessons) else None
    return prev_lesson, next_lesson


async def get_next_lesson_order(session: AsyncSession, course_id: int) -> int:
    res = await session.execute(
        select(func.coalesce(func.max(Lesson.order_num), 0)).where(
            Lesson.course_id == course_id
        )
    )
    return (res.scalar_one() or 0) + 1


async def create_lesson(session: AsyncSession, data: LessonCreate) -> Lesson:
    lesson = Lesson(
        course_id=data.course_id,
        title=data.title.strip(),
        description=data.description.strip(),
        order_num=data.order_num,
        telegram_file_id=data.telegram_file_id,
        telegram_file_unique_id=data.telegram_file_unique_id,
        backup_file_id=data.backup_file_id,
        duration_seconds=data.duration_seconds,
        is_active=data.is_active,
    )
    session.add(lesson)
    await session.flush()
    return lesson


async def update_lesson(
    session: AsyncSession, lesson_id: int, data: LessonUpdate
) -> Optional[Lesson]:
    lesson = await get_lesson(session, lesson_id)
    if lesson is None:
        return None
    if data.course_id is not None:
        lesson.course_id = data.course_id
    if data.title is not None:
        lesson.title = data.title.strip()
    if data.description is not None:
        lesson.description = data.description.strip()
    if data.order_num is not None:
        lesson.order_num = data.order_num
    if data.telegram_file_id is not None:
        lesson.telegram_file_id = data.telegram_file_id or None
    if data.telegram_file_unique_id is not None:
        lesson.telegram_file_unique_id = data.telegram_file_unique_id or None
    if data.backup_file_id is not None:
        lesson.backup_file_id = data.backup_file_id or None
    if data.duration_seconds is not None:
        lesson.duration_seconds = data.duration_seconds
    if data.is_active is not None:
        lesson.is_active = data.is_active
    lesson.updated_at = utcnow()
    await session.flush()
    return lesson


async def attach_video_file_id(
    session: AsyncSession,
    lesson_id: int,
    file_id: str,
    file_unique_id: str | None = None,
    duration_seconds: int | None = None,
    backup_channel_message_id: int | None = None,
) -> Optional[Lesson]:
    lesson = await get_lesson(session, lesson_id)
    if lesson is None:
        return None
    if lesson.telegram_file_id and lesson.telegram_file_id != file_id:
        lesson.backup_file_id = lesson.telegram_file_id
    lesson.telegram_file_id = file_id
    if file_unique_id:
        lesson.telegram_file_unique_id = file_unique_id
    if duration_seconds is not None:
        lesson.duration_seconds = duration_seconds
    if backup_channel_message_id is not None:
        lesson.backup_channel_message_id = backup_channel_message_id
    lesson.updated_at = utcnow()
    await session.flush()
    return lesson


async def reorder_lessons(
    session: AsyncSession, items: list[LessonReorderItem]
) -> int:
    updated = 0
    now = utcnow()
    for item in items:
        lesson = await get_lesson(session, item.lesson_id)
        if lesson is not None:
            lesson.order_num = item.order_num
            lesson.updated_at = now
            updated += 1
    await session.flush()
    return updated


async def delete_lesson(session: AsyncSession, lesson_id: int) -> bool:
    lesson = await get_lesson(session, lesson_id)
    if lesson is None:
        return False
    await session.delete(lesson)
    await session.flush()
    return True


async def export_video_file_ids(session: AsyncSession) -> list[VideoFileIdBackupItem]:
    lessons = await list_lessons(session, active_only=False)
    items: list[VideoFileIdBackupItem] = []
    for l in lessons:
        items.append(
            VideoFileIdBackupItem(
                lesson_id=l.id,
                course_slug=l.course.slug if l.course else "",
                lesson_title=l.title,
                order_num=l.order_num,
                telegram_file_id=l.telegram_file_id,
                telegram_file_unique_id=l.telegram_file_unique_id,
                backup_file_id=l.backup_file_id,
                backup_channel_message_id=l.backup_channel_message_id,
            )
        )
    return items


async def import_video_file_ids(
    session: AsyncSession, items: list[VideoFileIdBackupItem]
) -> int:
    updated = 0
    now = utcnow()
    for item in items:
        lesson = await get_lesson(session, item.lesson_id)
        if lesson is None and item.course_slug:
            res = await session.execute(
                select(Lesson)
                .join(Course, Lesson.course_id == Course.id)
                .where(
                    Course.slug == item.course_slug,
                    Lesson.order_num == item.order_num,
                )
            )
            lesson = res.scalar_one_or_none()
        if lesson is not None:
            if lesson.telegram_file_id and item.telegram_file_id != lesson.telegram_file_id:
                lesson.backup_file_id = lesson.telegram_file_id
            lesson.telegram_file_id = item.telegram_file_id
            lesson.telegram_file_unique_id = item.telegram_file_unique_id
            if item.backup_channel_message_id is not None:
                lesson.backup_channel_message_id = item.backup_channel_message_id
            lesson.updated_at = now
            updated += 1
    await session.flush()
    return updated
