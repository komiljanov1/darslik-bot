from __future__ import annotations

from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.assessment import (
    AnswerOption,
    Question,
    Test,
    TestAnswer,
    TestAttempt,
)
from app.models.content import Course, Subject
from app.schemas.test import QuestionCreate, QuestionUpdate, TestCreate, TestUpdate
from app.services.utils import utcnow


async def list_tests(
    session: AsyncSession,
    course_id: Optional[int] = None,
    active_only: bool = True,
) -> list[dict]:
    stmt = (
        select(Test)
        .join(Course, Test.course_id == Course.id)
        .order_by(Test.id.asc())
    )
    if course_id is not None:
        stmt = stmt.where(Test.course_id == course_id)
    if active_only:
        stmt = stmt.where(Test.is_active.is_(True), Course.is_active.is_(True))

    tests = list((await session.execute(stmt)).scalars().all())
    results: list[dict] = []
    for t in tests:
        q_count = (
            await session.execute(
                select(func.count(Question.id)).where(Question.test_id == t.id)
            )
        ).scalar_one() or 0
        att_res = await session.execute(
            select(
                func.count(TestAttempt.id),
                func.coalesce(func.avg(TestAttempt.score_percent), 0.0),
            ).where(TestAttempt.test_id == t.id, TestAttempt.status == "completed")
        )
        att_row = att_res.one()
        results.append(
            {
                "test": t,
                "course_title": t.course.title if t.course else "",
                "subject_name": (
                    t.course.subject.name if t.course and t.course.subject else ""
                ),
                "questions_count": q_count,
                "attempts_count": att_row[0] or 0,
                "average_score": round(float(att_row[1] or 0.0), 1),
            }
        )
    return results


async def get_test(session: AsyncSession, test_id: int) -> Optional[Test]:
    res = await session.execute(select(Test).where(Test.id == test_id))
    return res.scalar_one_or_none()


async def get_test_questions(session: AsyncSession, test_id: int) -> list[Question]:
    res = await session.execute(
        select(Question)
        .where(Question.test_id == test_id)
        .order_by(Question.order_num.asc(), Question.id.asc())
    )
    return list(res.scalars().all())


async def create_test(session: AsyncSession, data: TestCreate) -> Test:
    test = Test(
        course_id=data.course_id,
        title=data.title.strip(),
        description=data.description.strip(),
        pass_percentage=data.pass_percentage,
        is_active=data.is_active,
    )
    session.add(test)
    await session.flush()
    return test


async def update_test(
    session: AsyncSession, test_id: int, data: TestUpdate
) -> Optional[Test]:
    test = await get_test(session, test_id)
    if test is None:
        return None
    if data.course_id is not None:
        test.course_id = data.course_id
    if data.title is not None:
        test.title = data.title.strip()
    if data.description is not None:
        test.description = data.description.strip()
    if data.pass_percentage is not None:
        test.pass_percentage = data.pass_percentage
    if data.is_active is not None:
        test.is_active = data.is_active
    test.updated_at = utcnow()
    await session.flush()
    return test


async def delete_test(session: AsyncSession, test_id: int) -> bool:
    test = await get_test(session, test_id)
    if test is None:
        return False
    await session.delete(test)
    await session.flush()
    return True


async def add_question(
    session: AsyncSession, test_id: int, data: QuestionCreate
) -> Question:
    q = Question(
        test_id=test_id,
        question_text=data.question_text.strip(),
        explanation=data.explanation.strip() if data.explanation else None,
        order_num=data.order_num,
    )
    session.add(q)
    await session.flush()

    for opt in sorted(data.options, key=lambda o: o.option_label):
        session.add(
            AnswerOption(
                question_id=q.id,
                option_label=opt.option_label,
                option_text=opt.option_text.strip(),
                is_correct=opt.is_correct,
            )
        )
    await session.flush()
    await session.refresh(q)
    return q


async def update_question(
    session: AsyncSession, question_id: int, data: QuestionUpdate
) -> Optional[Question]:
    res = await session.execute(select(Question).where(Question.id == question_id))
    q = res.scalar_one_or_none()
    if q is None:
        return None

    if data.question_text is not None:
        q.question_text = data.question_text.strip()
    if data.explanation is not None:
        q.explanation = data.explanation.strip() or None
    if data.order_num is not None:
        q.order_num = data.order_num

    if data.options is not None:
        existing_opts = list(
            (
                await session.execute(
                    select(AnswerOption).where(AnswerOption.question_id == q.id)
                )
            )
            .scalars()
            .all()
        )
        for old_opt in existing_opts:
            await session.delete(old_opt)
        await session.flush()
        for opt in sorted(data.options, key=lambda o: o.option_label):
            session.add(
                AnswerOption(
                    question_id=q.id,
                    option_label=opt.option_label,
                    option_text=opt.option_text.strip(),
                    is_correct=opt.is_correct,
                )
            )

    q.updated_at = utcnow()
    await session.flush()
    await session.refresh(q)
    return q


async def delete_question(session: AsyncSession, question_id: int) -> bool:
    res = await session.execute(select(Question).where(Question.id == question_id))
    q = res.scalar_one_or_none()
    if q is None:
        return False
    await session.delete(q)
    await session.flush()
    return True


async def start_test_attempt(
    session: AsyncSession, user_id: int, test_id: int
) -> tuple[Optional[TestAttempt], list[Question]]:
    questions = await get_test_questions(session, test_id)
    if not questions:
        return None, []
    attempt = TestAttempt(
        user_id=user_id,
        test_id=test_id,
        total_questions=len(questions),
        correct_answers=0,
        wrong_answers=0,
        score_percent=0.0,
        status="in_progress",
        started_at=utcnow(),
    )
    session.add(attempt)
    await session.flush()
    return attempt, questions


async def submit_answer(
    session: AsyncSession,
    attempt_id: int,
    question_id: int,
    selected_option_id: int,
) -> Optional[TestAnswer]:
    opt_res = await session.execute(
        select(AnswerOption).where(
            AnswerOption.id == selected_option_id,
            AnswerOption.question_id == question_id,
        )
    )
    option = opt_res.scalar_one_or_none()
    if option is None:
        return None

    existing_res = await session.execute(
        select(TestAnswer).where(
            TestAnswer.attempt_id == attempt_id,
            TestAnswer.question_id == question_id,
        )
    )
    existing = existing_res.scalar_one_or_none()
    if existing is not None:
        existing.selected_option_id = option.id
        existing.is_correct = option.is_correct
        existing.answered_at = utcnow()
        await session.flush()
        return existing

    ans = TestAnswer(
        attempt_id=attempt_id,
        question_id=question_id,
        selected_option_id=option.id,
        is_correct=option.is_correct,
        answered_at=utcnow(),
    )
    session.add(ans)
    await session.flush()
    return ans


async def finalize_test_attempt(
    session: AsyncSession, attempt_id: int
) -> Optional[dict]:
    att_res = await session.execute(
        select(TestAttempt).where(TestAttempt.id == attempt_id)
    )
    attempt = att_res.scalar_one_or_none()
    if attempt is None:
        return None

    questions = await get_test_questions(session, attempt.test_id)
    ans_res = await session.execute(
        select(TestAnswer).where(TestAnswer.attempt_id == attempt.id)
    )
    answers_by_q = {a.question_id: a for a in ans_res.scalars().all()}

    correct_count = 0
    review_items: list[dict] = []
    for idx, q in enumerate(questions, start=1):
        ans = answers_by_q.get(q.id)
        correct_opt = next((o for o in q.options if o.is_correct), None)
        selected_opt = (
            next((o for o in q.options if o.id == ans.selected_option_id), None)
            if ans
            else None
        )
        is_ok = bool(ans and ans.is_correct)
        if is_ok:
            correct_count += 1
        review_items.append(
            {
                "index": idx,
                "question_text": q.question_text,
                "selected_label": selected_opt.option_label if selected_opt else "—",
                "selected_text": selected_opt.option_text if selected_opt else "Javob berilmagan",
                "correct_label": correct_opt.option_label if correct_opt else "—",
                "correct_text": correct_opt.option_text if correct_opt else "",
                "is_correct": is_ok,
                "explanation": q.explanation,
            }
        )

    total = len(questions)
    wrong_count = max(0, total - correct_count)
    score_percent = round((correct_count / total) * 100.0, 1) if total > 0 else 0.0

    attempt.total_questions = total
    attempt.correct_answers = correct_count
    attempt.wrong_answers = wrong_count
    attempt.score_percent = score_percent
    attempt.status = "completed"
    attempt.completed_at = utcnow()
    await session.flush()

    return {
        "attempt": attempt,
        "total_questions": total,
        "correct_answers": correct_count,
        "wrong_answers": wrong_count,
        "score_percent": score_percent,
        "review_items": review_items,
    }


async def get_user_test_statistics(session: AsyncSession, user_id: int) -> dict:
    attempts_res = await session.execute(
        select(TestAttempt)
        .join(Test, TestAttempt.test_id == Test.id)
        .join(Course, Test.course_id == Course.id)
        .join(Subject, Course.subject_id == Subject.id)
        .where(
            TestAttempt.user_id == user_id,
            TestAttempt.status == "completed",
        )
        .order_by(TestAttempt.completed_at.desc())
    )
    attempts = list(attempts_res.scalars().all())
    if not attempts:
        return {
            "total_attempts": 0,
            "best_score": 0.0,
            "average_score": 0.0,
            "subject_stats": [],
            "recent_attempts": [],
        }

    total_attempts = len(attempts)
    best_score = round(max(a.score_percent for a in attempts), 1)
    average_score = round(sum(a.score_percent for a in attempts) / total_attempts, 1)

    by_subject: dict[str, list[float]] = {}
    for a in attempts:
        subj_name = (
            a.test.course.subject.name
            if a.test and a.test.course and a.test.course.subject
            else "Boshqa"
        )
        by_subject.setdefault(subj_name, []).append(a.score_percent)

    subject_stats = [
        {
            "subject_name": subj_name,
            "attempts_count": len(scores),
            "average_score": round(sum(scores) / len(scores), 1),
            "best_score": round(max(scores), 1),
        }
        for subj_name, scores in by_subject.items()
    ]

    return {
        "total_attempts": total_attempts,
        "best_score": best_score,
        "average_score": average_score,
        "subject_stats": subject_stats,
        "recent_attempts": attempts[:10],
    }
