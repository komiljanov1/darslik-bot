from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_admin
from app.core.database import get_db
from app.models.admin import AdminUser
from app.models.billing import Payment
from app.models.user import User
from app.schemas.billing import PaymentOut

router = APIRouter(prefix="/payments", tags=["To‘lovlar"])


@router.get("", response_model=list[PaymentOut])
async def list_payments(
    provider: Optional[str] = Query(default=None),
    status: Optional[str] = Query(default=None),
    is_demo: Optional[bool] = Query(default=None),
    q: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    session: AsyncSession = Depends(get_db),
    _: AdminUser = Depends(get_current_admin),
) -> list[PaymentOut]:
    stmt = (
        select(Payment)
        .join(User, Payment.user_id == User.id)
        .order_by(Payment.created_at.desc(), Payment.id.desc())
    )
    if provider:
        stmt = stmt.where(Payment.provider == provider)
    if status:
        stmt = stmt.where(Payment.status == status)
    if is_demo is not None:
        stmt = stmt.where(Payment.is_demo.is_(is_demo))
    if q:
        term = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                Payment.merchant_trans_id.ilike(term),
                Payment.provider_trans_id.ilike(term),
                User.full_name.ilike(term),
            )
        )
    payments = list((await session.execute(stmt.limit(limit))).scalars().all())
    return [
        PaymentOut(
            id=p.id,
            user_id=p.user_id,
            user_full_name=p.user.full_name if p.user else "",
            user_telegram_id=p.user.telegram_id if p.user else None,
            provider=p.provider,
            amount_uzs=p.amount_uzs,
            status=p.status,
            is_demo=p.is_demo,
            merchant_trans_id=p.merchant_trans_id,
            provider_trans_id=p.provider_trans_id,
            paid_at=p.paid_at,
            cancelled_at=p.cancelled_at,
            created_at=p.created_at,
        )
        for p in payments
    ]
