from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Any, Optional

from sqlalchemy import JSON, BigInteger, Boolean, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.user import User


class Payment(Base, TimestampMixin):
    __tablename__ = "payments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    provider: Mapped[str] = mapped_column(
        String(32), nullable=False, index=True
    )  # click | payme | demo
    amount_uzs: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), default="pending", nullable=False, index=True
    )  # pending | processing | paid | cancelled | failed | refunded
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, index=True, nullable=False)

    merchant_trans_id: Mapped[str] = mapped_column(
        String(128), unique=True, index=True, nullable=False
    )
    provider_trans_id: Mapped[Optional[str]] = mapped_column(
        String(128), index=True, nullable=True
    )
    provider_prepare_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    provider_time_ms: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    cancel_reason: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    raw_payload: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)

    paid_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    cancelled_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    user: Mapped["User"] = relationship("User", back_populates="payments", lazy="selectin")
    subscription: Mapped[Optional["Subscription"]] = relationship(
        "Subscription", back_populates="payment", uselist=False
    )


class Subscription(Base, TimestampMixin):
    __tablename__ = "subscriptions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    plan_name: Mapped[str] = mapped_column(
        String(100), default="Premium 365 kun", nullable=False
    )
    source: Mapped[str] = mapped_column(
        String(32), nullable=False, index=True
    )  # paid | referral_bonus | admin_grant | demo
    status: Mapped[str] = mapped_column(
        String(32), default="active", nullable=False, index=True
    )  # active | expired | cancelled
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, index=True
    )
    reminder_7d_sent: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    reminder_3d_sent: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    payment_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("payments.id", ondelete="SET NULL"), nullable=True
    )
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    user: Mapped["User"] = relationship("User", back_populates="subscriptions", lazy="selectin")
    payment: Mapped[Optional["Payment"]] = relationship("Payment", back_populates="subscription")
