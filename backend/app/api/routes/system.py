from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_client_ip, get_current_admin
from app.core.config import settings
from app.core.database import get_db
from app.models.admin import AdminUser, AuditLog
from app.schemas.admin import AuditLogOut
from app.services.admin_service import record_audit_log
from app.services.backup_service import create_json_backup, list_backup_files

router = APIRouter(prefix="/system", tags=["Tizim va Xavfsizlik"])


@router.get("/audit-logs", response_model=list[AuditLogOut])
async def get_audit_logs(
    limit: int = Query(default=100, ge=1, le=500),
    session: AsyncSession = Depends(get_db),
    _: AdminUser = Depends(get_current_admin),
) -> list[AuditLogOut]:
    rows = list(
        (
            await session.execute(
                select(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit)
            )
        )
        .scalars()
        .all()
    )
    return [AuditLogOut.model_validate(r) for r in rows]


@router.get("/payment-status")
async def get_payment_integrations_status(
    _: AdminUser = Depends(get_current_admin),
) -> dict:
    return {
        "payment_demo_mode": settings.PAYMENT_DEMO_MODE,
        "click_configured": settings.is_click_configured,
        "payme_configured": settings.is_payme_configured,
        "payme_test_mode": settings.PAYME_TEST_MODE,
        "premium_price_uzs": settings.PREMIUM_PRICE_UZS,
        "premium_duration_days": settings.PREMIUM_DURATION_DAYS,
    }


@router.get("/backups")
async def get_backups(_: AdminUser = Depends(get_current_admin)) -> list[dict]:
    return list_backup_files()


@router.post("/backups")
async def trigger_backup(
    request: Request,
    session: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(get_current_admin),
) -> dict:
    info = await create_json_backup(session)
    await record_audit_log(
        session=session,
        admin_user_id=admin.id,
        actor_name=admin.username,
        action="create_backup",
        entity_type="system",
        entity_id=info["filename"],
        details=info["counts"],
        ip_address=get_client_ip(request),
    )
    await session.commit()
    return info


@router.get("/backups/{filename}")
async def download_backup(
    filename: str,
    _: AdminUser = Depends(get_current_admin),
) -> FileResponse:
    backup_dir = Path(settings.BACKUP_DIR).resolve()
    target = (backup_dir / filename).resolve()
    if not str(target).startswith(str(backup_dir)) or not target.is_file():
        raise HTTPException(status_code=404, detail="Zaxira fayli topilmadi.")
    return FileResponse(
        path=target,
        media_type="application/json",
        filename=target.name,
    )
