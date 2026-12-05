from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_client_ip, get_current_admin
from app.core.database import get_db
from app.models.admin import AdminUser
from app.models.content import Lesson
from app.schemas.content import (
    LessonCreate,
    LessonOut,
    LessonReorderRequest,
    LessonUpdate,
    VideoFileIdBackupItem,
    VideoFileIdImportRequest,
)
from app.services.admin_service import record_audit_log
from app.services.content_service import (
    create_lesson,
    delete_lesson,
    export_video_file_ids,
    get_course,
    get_lesson,
    import_video_file_ids,
    list_lessons,
    reorder_lessons,
    update_lesson,
)

router = APIRouter(prefix="/lessons", tags=["Video darslar"])


def _to_lesson_out(lesson: Lesson) -> LessonOut:
    course = lesson.course
    subj = course.subject if course else None
    return LessonOut(
        id=lesson.id,
        course_id=lesson.course_id,
        course_title=course.title if course else "",
        subject_id=subj.id if subj else None,
        subject_name=subj.name if subj else "",
        title=lesson.title,
        description=lesson.description,
        order_num=lesson.order_num,
        telegram_file_id=lesson.telegram_file_id,
        telegram_file_unique_id=lesson.telegram_file_unique_id,
        backup_file_id=lesson.backup_file_id,
        backup_channel_message_id=lesson.backup_channel_message_id,
        duration_seconds=lesson.duration_seconds,
        is_active=lesson.is_active,
        has_video=bool(lesson.telegram_file_id or lesson.backup_file_id),
        created_at=lesson.created_at,
        updated_at=lesson.updated_at,
    )


@router.get("", response_model=list[LessonOut])
async def get_lessons(
    course_id: Optional[int] = Query(default=None),
    session: AsyncSession = Depends(get_db),
    _: AdminUser = Depends(get_current_admin),
) -> list[LessonOut]:
    lessons = await list_lessons(session, course_id=course_id, active_only=False)
    return [_to_lesson_out(l) for l in lessons]


@router.post("", response_model=LessonOut, status_code=status.HTTP_201_CREATED)
async def post_lesson(
    payload: LessonCreate,
    request: Request,
    session: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(get_current_admin),
) -> LessonOut:
    course = await get_course(session, payload.course_id)
    if course is None:
        raise HTTPException(status_code=404, detail="Darslik topilmadi.")
    lesson = await create_lesson(session, payload)
    await record_audit_log(
        session=session,
        admin_user_id=admin.id,
        actor_name=admin.username,
        action="create_lesson",
        entity_type="lesson",
        entity_id=lesson.id,
        details={"title": lesson.title, "course_id": lesson.course_id},
        ip_address=get_client_ip(request),
    )
    await session.commit()
    await session.refresh(lesson)
    return _to_lesson_out(lesson)


@router.put("/{lesson_id}", response_model=LessonOut)
async def put_lesson(
    lesson_id: int,
    payload: LessonUpdate,
    request: Request,
    session: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(get_current_admin),
) -> LessonOut:
    lesson = await update_lesson(session, lesson_id, payload)
    if lesson is None:
        raise HTTPException(status_code=404, detail="Video dars topilmadi.")
    await record_audit_log(
        session=session,
        admin_user_id=admin.id,
        actor_name=admin.username,
        action="update_lesson",
        entity_type="lesson",
        entity_id=lesson.id,
        details=payload.model_dump(exclude_none=True),
        ip_address=get_client_ip(request),
    )
    await session.commit()
    await session.refresh(lesson)
    return _to_lesson_out(lesson)


@router.post("/reorder")
async def post_reorder_lessons(
    payload: LessonReorderRequest,
    request: Request,
    session: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(get_current_admin),
) -> dict:
    updated = await reorder_lessons(session, payload.items)
    await record_audit_log(
        session=session,
        admin_user_id=admin.id,
        actor_name=admin.username,
        action="reorder_lessons",
        entity_type="lesson",
        details={"updated_count": updated},
        ip_address=get_client_ip(request),
    )
    await session.commit()
    return {"updated": updated}


@router.delete("/{lesson_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_lesson(
    lesson_id: int,
    request: Request,
    session: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(get_current_admin),
) -> None:
    lesson = await get_lesson(session, lesson_id)
    if lesson is None:
        raise HTTPException(status_code=404, detail="Video dars topilmadi.")
    title = lesson.title
    await delete_lesson(session, lesson_id)
    await record_audit_log(
        session=session,
        admin_user_id=admin.id,
        actor_name=admin.username,
        action="delete_lesson",
        entity_type="lesson",
        entity_id=lesson_id,
        details={"title": title},
        ip_address=get_client_ip(request),
    )
    await session.commit()


@router.get("/file-ids/export", response_model=list[VideoFileIdBackupItem])
async def get_file_ids_export(
    session: AsyncSession = Depends(get_db),
    _: AdminUser = Depends(get_current_admin),
) -> list[VideoFileIdBackupItem]:
    return await export_video_file_ids(session)


@router.post("/file-ids/import")
async def post_file_ids_import(
    payload: VideoFileIdImportRequest,
    request: Request,
    session: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(get_current_admin),
) -> dict:
    updated = await import_video_file_ids(session, payload.items)
    await record_audit_log(
        session=session,
        admin_user_id=admin.id,
        actor_name=admin.username,
        action="import_file_ids",
        entity_type="lesson",
        details={"imported_count": updated},
        ip_address=get_client_ip(request),
    )
    await session.commit()
    return {"updated": updated}
