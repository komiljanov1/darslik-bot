from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_client_ip, get_current_admin
from app.core.database import get_db
from app.models.admin import AdminUser
from app.schemas.content import SubjectCreate, SubjectOut, SubjectUpdate
from app.services.admin_service import record_audit_log
from app.services.content_service import (
    create_subject,
    delete_subject,
    get_subject,
    list_subjects,
    update_subject,
)

router = APIRouter(prefix="/subjects", tags=["Fanlar"])


@router.get("", response_model=list[SubjectOut])
async def get_subjects(
    session: AsyncSession = Depends(get_db),
    _: AdminUser = Depends(get_current_admin),
) -> list[SubjectOut]:
    rows = await list_subjects(session, active_only=False)
    return [
        SubjectOut(
            id=r["subject"].id,
            name=r["subject"].name,
            slug=r["subject"].slug,
            icon=r["subject"].icon,
            description=r["subject"].description,
            image_url=r["subject"].image_url,
            sort_order=r["subject"].sort_order,
            is_active=r["subject"].is_active,
            courses_count=r["courses_count"],
            lessons_count=r["lessons_count"],
            created_at=r["subject"].created_at,
            updated_at=r["subject"].updated_at,
        )
        for r in rows
    ]


@router.post("", response_model=SubjectOut, status_code=status.HTTP_201_CREATED)
async def post_subject(
    payload: SubjectCreate,
    request: Request,
    session: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(get_current_admin),
) -> SubjectOut:
    subj = await create_subject(session, payload)
    await record_audit_log(
        session=session,
        admin_user_id=admin.id,
        actor_name=admin.username,
        action="create_subject",
        entity_type="subject",
        entity_id=subj.id,
        details={"name": subj.name},
        ip_address=get_client_ip(request),
    )
    await session.commit()
    return SubjectOut(
        id=subj.id,
        name=subj.name,
        slug=subj.slug,
        icon=subj.icon,
        description=subj.description,
        image_url=subj.image_url,
        sort_order=subj.sort_order,
        is_active=subj.is_active,
        courses_count=0,
        lessons_count=0,
        created_at=subj.created_at,
        updated_at=subj.updated_at,
    )


@router.put("/{subject_id}", response_model=SubjectOut)
async def put_subject(
    subject_id: int,
    payload: SubjectUpdate,
    request: Request,
    session: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(get_current_admin),
) -> SubjectOut:
    subj = await update_subject(session, subject_id, payload)
    if subj is None:
        raise HTTPException(status_code=404, detail="Fan topilmadi.")
    await record_audit_log(
        session=session,
        admin_user_id=admin.id,
        actor_name=admin.username,
        action="update_subject",
        entity_type="subject",
        entity_id=subj.id,
        details=payload.model_dump(exclude_none=True),
        ip_address=get_client_ip(request),
    )
    await session.commit()
    rows = [r for r in await list_subjects(session, active_only=False) if r["subject"].id == subj.id]
    r = rows[0]
    return SubjectOut(
        id=subj.id,
        name=subj.name,
        slug=subj.slug,
        icon=subj.icon,
        description=subj.description,
        image_url=subj.image_url,
        sort_order=subj.sort_order,
        is_active=subj.is_active,
        courses_count=r["courses_count"],
        lessons_count=r["lessons_count"],
        created_at=subj.created_at,
        updated_at=subj.updated_at,
    )


@router.delete("/{subject_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_subject(
    subject_id: int,
    request: Request,
    session: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(get_current_admin),
) -> None:
    subj = await get_subject(session, subject_id)
    if subj is None:
        raise HTTPException(status_code=404, detail="Fan topilmadi.")
    name = subj.name
    await delete_subject(session, subject_id)
    await record_audit_log(
        session=session,
        admin_user_id=admin.id,
        actor_name=admin.username,
        action="delete_subject",
        entity_type="subject",
        entity_id=subject_id,
        details={"name": name},
        ip_address=get_client_ip(request),
    )
    await session.commit()
