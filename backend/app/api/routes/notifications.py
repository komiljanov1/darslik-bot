from __future__ import annotations

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_client_ip, get_current_admin
from app.core.database import get_db
from app.models.admin import AdminUser, Notification
from app.schemas.admin import NotificationCreateRequest, NotificationOut
from app.services.admin_service import record_audit_log
from app.services.notification_service import dispatch_notification

router = APIRouter(prefix="/notifications", tags=["Xabarnomalar"])


@router.get("", response_model=list[NotificationOut])
async def list_notifications(
    session: AsyncSession = Depends(get_db),
    _: AdminUser = Depends(get_current_admin),
) -> list[NotificationOut]:
    rows = list(
        (
            await session.execute(
                select(Notification).order_by(Notification.created_at.desc()).limit(100)
            )
        )
        .scalars()
        .all()
    )
    return [NotificationOut.model_validate(r) for r in rows]


@router.post("", response_model=NotificationOut, status_code=status.HTTP_201_CREATED)
async def create_and_send_notification(
    payload: NotificationCreateRequest,
    request: Request,
    session: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(get_current_admin),
) -> NotificationOut:
    notif = Notification(
        title=payload.title.strip(),
        message=payload.message.strip(),
        target_audience=payload.target_audience,
        notification_type=payload.notification_type,
        target_user_id=payload.target_user_id,
        created_by_admin_id=admin.id,
        status="pending",
    )
    session.add(notif)
    await session.flush()

    await dispatch_notification(session, notif)
    await record_audit_log(
        session=session,
        admin_user_id=admin.id,
        actor_name=admin.username,
        action="send_notification",
        entity_type="notification",
        entity_id=notif.id,
        details={
            "audience": notif.target_audience,
            "type": notif.notification_type,
            "sent_count": notif.sent_count,
        },
        ip_address=get_client_ip(request),
    )
    await session.commit()
    return NotificationOut.model_validate(notif)
