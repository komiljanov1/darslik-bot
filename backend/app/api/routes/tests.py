from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_client_ip, get_current_admin
from app.core.database import get_db
from app.models.admin import AdminUser
from app.schemas.test import (
    QuestionCreate,
    QuestionOut,
    QuestionUpdate,
    TestCreate,
    TestDetailOut,
    TestOut,
    TestUpdate,
)
from app.services.admin_service import record_audit_log
from app.services.content_service import get_course
from app.services.test_service import (
    add_question,
    create_test,
    delete_question,
    delete_test,
    get_test,
    get_test_questions,
    list_tests,
    update_question,
    update_test,
)

router = APIRouter(prefix="/tests", tags=["Testlar"])


@router.get("", response_model=list[TestOut])
async def get_tests(
    course_id: Optional[int] = Query(default=None),
    session: AsyncSession = Depends(get_db),
    _: AdminUser = Depends(get_current_admin),
) -> list[TestOut]:
    rows = await list_tests(session, course_id=course_id, active_only=False)
    return [
        TestOut(
            id=r["test"].id,
            course_id=r["test"].course_id,
            course_title=r["course_title"],
            subject_name=r["subject_name"],
            title=r["test"].title,
            description=r["test"].description,
            pass_percentage=r["test"].pass_percentage,
            is_active=r["test"].is_active,
            questions_count=r["questions_count"],
            attempts_count=r["attempts_count"],
            average_score=r["average_score"],
            created_at=r["test"].created_at,
            updated_at=r["test"].updated_at,
        )
        for r in rows
    ]


@router.get("/{test_id}", response_model=TestDetailOut)
async def get_test_detail(
    test_id: int,
    session: AsyncSession = Depends(get_db),
    _: AdminUser = Depends(get_current_admin),
) -> TestDetailOut:
    rows = [r for r in await list_tests(session, active_only=False) if r["test"].id == test_id]
    if not rows:
        raise HTTPException(status_code=404, detail="Test topilmadi.")
    r = rows[0]
    questions = await get_test_questions(session, test_id)
    return TestDetailOut(
        id=r["test"].id,
        course_id=r["test"].course_id,
        course_title=r["course_title"],
        subject_name=r["subject_name"],
        title=r["test"].title,
        description=r["test"].description,
        pass_percentage=r["test"].pass_percentage,
        is_active=r["test"].is_active,
        questions_count=r["questions_count"],
        attempts_count=r["attempts_count"],
        average_score=r["average_score"],
        created_at=r["test"].created_at,
        updated_at=r["test"].updated_at,
        questions=[QuestionOut.model_validate(q) for q in questions],
    )


@router.post("", response_model=TestOut, status_code=status.HTTP_201_CREATED)
async def post_test(
    payload: TestCreate,
    request: Request,
    session: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(get_current_admin),
) -> TestOut:
    course = await get_course(session, payload.course_id)
    if course is None:
        raise HTTPException(status_code=404, detail="Darslik topilmadi.")
    test = await create_test(session, payload)
    await record_audit_log(
        session=session,
        admin_user_id=admin.id,
        actor_name=admin.username,
        action="create_test",
        entity_type="test",
        entity_id=test.id,
        details={"title": test.title, "course_id": test.course_id},
        ip_address=get_client_ip(request),
    )
    await session.commit()
    return TestOut(
        id=test.id,
        course_id=test.course_id,
        course_title=course.title,
        subject_name=course.subject.name if course.subject else "",
        title=test.title,
        description=test.description,
        pass_percentage=test.pass_percentage,
        is_active=test.is_active,
        questions_count=0,
        attempts_count=0,
        average_score=0.0,
        created_at=test.created_at,
        updated_at=test.updated_at,
    )


@router.put("/{test_id}", response_model=TestOut)
async def put_test(
    test_id: int,
    payload: TestUpdate,
    request: Request,
    session: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(get_current_admin),
) -> TestOut:
    test = await update_test(session, test_id, payload)
    if test is None:
        raise HTTPException(status_code=404, detail="Test topilmadi.")
    await record_audit_log(
        session=session,
        admin_user_id=admin.id,
        actor_name=admin.username,
        action="update_test",
        entity_type="test",
        entity_id=test.id,
        details=payload.model_dump(exclude_none=True),
        ip_address=get_client_ip(request),
    )
    await session.commit()
    rows = [r for r in await list_tests(session, active_only=False) if r["test"].id == test.id]
    r = rows[0]
    return TestOut(
        id=test.id,
        course_id=test.course_id,
        course_title=r["course_title"],
        subject_name=r["subject_name"],
        title=test.title,
        description=test.description,
        pass_percentage=test.pass_percentage,
        is_active=test.is_active,
        questions_count=r["questions_count"],
        attempts_count=r["attempts_count"],
        average_score=r["average_score"],
        created_at=test.created_at,
        updated_at=test.updated_at,
    )


@router.delete("/{test_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_test(
    test_id: int,
    request: Request,
    session: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(get_current_admin),
) -> None:
    test = await get_test(session, test_id)
    if test is None:
        raise HTTPException(status_code=404, detail="Test topilmadi.")
    title = test.title
    await delete_test(session, test_id)
    await record_audit_log(
        session=session,
        admin_user_id=admin.id,
        actor_name=admin.username,
        action="delete_test",
        entity_type="test",
        entity_id=test_id,
        details={"title": title},
        ip_address=get_client_ip(request),
    )
    await session.commit()


@router.post("/{test_id}/questions", response_model=QuestionOut, status_code=status.HTTP_201_CREATED)
async def post_question(
    test_id: int,
    payload: QuestionCreate,
    request: Request,
    session: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(get_current_admin),
) -> QuestionOut:
    test = await get_test(session, test_id)
    if test is None:
        raise HTTPException(status_code=404, detail="Test topilmadi.")
    q = await add_question(session, test_id, payload)
    await record_audit_log(
        session=session,
        admin_user_id=admin.id,
        actor_name=admin.username,
        action="add_question",
        entity_type="question",
        entity_id=q.id,
        details={"test_id": test_id},
        ip_address=get_client_ip(request),
    )
    await session.commit()
    return QuestionOut.model_validate(q)


@router.put("/questions/{question_id}", response_model=QuestionOut)
async def put_question(
    question_id: int,
    payload: QuestionUpdate,
    request: Request,
    session: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(get_current_admin),
) -> QuestionOut:
    q = await update_question(session, question_id, payload)
    if q is None:
        raise HTTPException(status_code=404, detail="Savol topilmadi.")
    await record_audit_log(
        session=session,
        admin_user_id=admin.id,
        actor_name=admin.username,
        action="update_question",
        entity_type="question",
        entity_id=q.id,
        ip_address=get_client_ip(request),
    )
    await session.commit()
    return QuestionOut.model_validate(q)


@router.delete("/questions/{question_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_question(
    question_id: int,
    request: Request,
    session: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(get_current_admin),
) -> None:
    deleted = await delete_question(session, question_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Savol topilmadi.")
    await record_audit_log(
        session=session,
        admin_user_id=admin.id,
        actor_name=admin.username,
        action="delete_question",
        entity_type="question",
        entity_id=question_id,
        ip_address=get_client_ip(request),
    )
    await session.commit()
