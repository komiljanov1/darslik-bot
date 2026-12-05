from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class SubscriptionOut(BaseModel):
    id: int
    user_id: int
    plan_name: str
    source: str
    status: str
    started_at: datetime
    expires_at: datetime
    payment_id: Optional[int] = None
    notes: Optional[str] = None

    model_config = {"from_attributes": True}


class SubscriptionGrantRequest(BaseModel):
    days: int = Field(default=365, ge=1, le=3650)
    notes: Optional[str] = Field(default="Admin tomonidan berildi", max_length=500)


class PaymentOut(BaseModel):
    id: int
    user_id: int
    user_full_name: str = ""
    user_telegram_id: Optional[int] = None
    provider: str
    amount_uzs: int
    status: str
    is_demo: bool
    merchant_trans_id: str
    provider_trans_id: Optional[str] = None
    paid_at: Optional[datetime] = None
    cancelled_at: Optional[datetime] = None
    created_at: datetime

    model_config = {"from_attributes": True}
