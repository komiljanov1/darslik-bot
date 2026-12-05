from __future__ import annotations

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.content import Course, Lesson
from app.services.progress_service import (
    get_course_progress,
    get_user_learning_overview,
    mark_lesson_completed,
    record_lesson_view,
)
from app.services.user_service import get_or_create_user


@pytest.mark.asyncio
async def test_progress_tracking_and_resume(db_session: AsyncSession) -> None:
    user, _ = await get_or_create_user(db_session, 5001, "Dilnoza")
    course = (
        await db_session.execute(select(Course).order_by(Course.id.asc()).limit(1))
    ).scalar_one()
    lessons = list(
        (
            await db_session.execute(
                select(Lesson)
                .where(Lesson.course_id == course.id)
                .order_by(Lesson.order_num.asc())
            )
        )
        .scalars()
        .all()
    )
    assert len(lessons) == 5

    # View lesson 1 and complete lessons 1 and 2 -> 2/5 = 40.0%
    await record_lesson_view(db_session, user, lessons[0])
    _, newly_1 = await mark_lesson_completed(db_session, user, lessons[0])
    _, newly_2 = await mark_lesson_completed(db_session, user, lessons[1])
    _, dup_2 = await mark_lesson_completed(db_session, user, lessons[1])
    assert newly_1 is True
    assert newly_2 is True
    assert dup_2 is False

    # View lesson 3 (not completed yet) -> should become last_lesson for Resume
    await record_lesson_view(db_session, user, lessons[2])
    await db_session.commit()

    c_prog = await get_course_progress(db_session, user.id, course.id)
    assert c_prog["completed_lessons"] == 2
    assert c_prog["incomplete_lessons"] == 3
    assert c_prog["percent"] == 40.0

    overview = await get_user_learning_overview(db_session, user)
    assert overview["completed_lessons"] == 2
    assert overview["incomplete_lessons"] == 3
    assert overview["started_subjects_count"] == 1
    assert overview["overall_percent"] == 40.0
    assert overview["last_lesson"].id == lessons[2].id
