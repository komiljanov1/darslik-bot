from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_client_ip, get_current_admin
from app.core.database import get_db
from app.models.admin import AdminUser
from app.schemas.content import CourseCreate, CourseOut, CourseUpdate
from app.services.admin_service import record_audit_log
from app.services.content_service import (
    create_course,
    delete_course,
    get_course,
    get_subject,
    list_courses,
    update_course,
)

router = APIRouter(prefix="/courses", tags=["Darsliklar"])


@router.get("", response_model=list[CourseOut])
async def get_courses(
    subject_id: Optional[int] = Query(default=None),
    session: AsyncSession = Depends(get_db),
    _: AdminUser = Depends(get_current_admin),
) -> list[CourseOut]:
    rows = await list_courses(session, subject_id=subject_id, active_only=False)
    return [
        CourseOut(
            id=r["course"].id,
            subject_id=r["course"].subject_id,
            subject_name=r["subject_name"],
            title=r["course"].title,
            slug=r["course"].slug,
            description=r["course"].description,
            is_free=r["course"].is_free,
            sort_order=r["course"].sort_order,
            is_active=r["course"].is_active,
            lessons_count=r["lessons_count"],
            tests_count=r["tests_count"],
            created_at=r["course"].created_at,
            updated_at=r["course"].updated_at,
        )
        for r in rows
    ]


@router.post("", response_model=CourseOut, status_code=status.HTTP_201_CREATED)
async def post_course(
    payload: CourseCreate,
    request: Request,
    session: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(get_current_admin),
) -> CourseOut:
    subj = await get_subject(session, payload.subject_id)
    if subj is None:
        raise HTTPException(status_code=404, detail="Bog‘langan fan topilmadi.")
    course = await create_course(session, payload)
    await record_audit_log(
        session=session,
        admin_user_id=admin.id,
        actor_name=admin.username,
        action="create_course",
        entity_type="course",
        entity_id=course.id,
        details={"title": course.title, "is_free": course.is_free},
        ip_address=get_client_ip(request),
    )
    await session.commit()
    return CourseOut(
        id=course.id,
        subject_id=course.subject_id,
        subject_name=subj.name,
        title=course.title,
        slug=course.slug,
        description=course.description,
        is_free=course.is_free,
        sort_order=course.sort_order,
        is_active=course.is_active,
        lessons_count=0,
        tests_count=0,
        created_at=course.created_at,
        updated_at=course.updated_at,
    )


@router.put("/{course_id}", response_model=CourseOut)
async def put_course(
    course_id: int,
    payload: CourseUpdate,
    request: Request,
    session: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(get_current_admin),
) -> CourseOut:
    course = await update_course(session, course_id, payload)
    if course is None:
        raise HTTPException(status_code=404, detail="Darslik topilmadi.")
    await record_audit_log(
        session=session,
        admin_user_id=admin.id,
        actor_name=admin.username,
        action="update_course",
        entity_type="course",
        entity_id=course.id,
        details=payload.model_dump(exclude_none=True),
        ip_address=get_client_ip(request),
    )
    await session.commit()
    rows = [r for r in await list_courses(session, active_only=False) if r["course"].id == course.id]
    r = rows[0]
    return CourseOut(
        id=course.id,
        subject_id=course.subject_id,
        subject_name=r["subject_name"],
        title=course.title,
        slug=course.slug,
        description=course.description,
        is_free=course.is_free,
        sort_order=course.sort_order,
        is_active=course.is_active,
        lessons_count=r["lessons_count"],
        tests_count=r["tests_count"],
        created_at=course.created_at,
        updated_at=course.updated_at,
    )


@router.delete("/{course_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_course(
    course_id: int,
    request: Request,
    session: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(get_current_admin),
) -> None:
    course = await get_course(session, course_id)
    if course is None:
        raise HTTPException(status_code=404, detail="Darslik topilmadi.")
    title = course.title
    await delete_course(session, course_id)
    await record_audit_log(
        session=session,
        admin_user_id=admin.id,
        actor_name=admin.username,
        action="delete_course",
        entity_type="course",
        entity_id=course_id,
        details={"title": title},
        ip_address=get_client_ip(request),
    )
    await session.commit()
