from __future__ import annotations

import pytest
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.assessment import Test as CourseTest
from app.schemas.test import AnswerOptionIn, QuestionCreate
from app.services.test_service import (
    finalize_test_attempt,
    get_user_test_statistics,
    start_test_attempt,
    submit_answer,
)
from app.services.user_service import get_or_create_user


@pytest.mark.asyncio
async def test_question_validation_requires_four_options_one_correct() -> None:
    with pytest.raises(ValidationError):
        QuestionCreate(
            question_text="2 + 2 = ?",
            options=[
                AnswerOptionIn(option_label="A", option_text="3", is_correct=True),
                AnswerOptionIn(option_label="B", option_text="4", is_correct=True),
                AnswerOptionIn(option_label="C", option_text="5", is_correct=False),
                AnswerOptionIn(option_label="D", option_text="6", is_correct=False),
            ],
        )


@pytest.mark.asyncio
async def test_quiz_execution_and_statistics(db_session: AsyncSession) -> None:
    user, _ = await get_or_create_user(db_session, 6001, "Jasur")
    test = (
        await db_session.execute(select(CourseTest).order_by(CourseTest.id.asc()).limit(1))
    ).scalar_one()

    attempt, questions = await start_test_attempt(db_session, user.id, test.id)
    assert attempt is not None
    assert len(questions) == 4

    # Answer 3 correctly, 1 wrongly -> 75.0%
    for idx, q in enumerate(questions):
        if idx < 3:
            opt = next(o for o in q.options if o.is_correct)
        else:
            opt = next(o for o in q.options if not o.is_correct)
        await submit_answer(db_session, attempt.id, q.id, opt.id)

    res = await finalize_test_attempt(db_session, attempt.id)
    assert res is not None
    assert res["total_questions"] == 4
    assert res["correct_answers"] == 3
    assert res["wrong_answers"] == 1
    assert res["score_percent"] == 75.0
    assert len(res["review_items"]) == 4

    stats = await get_user_test_statistics(db_session, user.id)
    assert stats["total_attempts"] == 1
    assert stats["best_score"] == 75.0
    assert stats["average_score"] == 75.0
    assert len(stats["subject_stats"]) == 1
