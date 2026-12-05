from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_admin
from app.core.database import get_db
from app.models.admin import AdminUser
from app.schemas.admin import DashboardStatsOut
from app.services.admin_service import get_dashboard_statistics

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("", response_model=DashboardStatsOut)
async def read_dashboard_stats(
    session: AsyncSession = Depends(get_db),
    _: AdminUser = Depends(get_current_admin),
) -> DashboardStatsOut:
    stats = await get_dashboard_statistics(session)
    return DashboardStatsOut(**stats)
