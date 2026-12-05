from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin, utcnow

if TYPE_CHECKING:
    from app.models.billing import Payment, Subscription
    from app.models.content import Course, Lesson
    from app.models.progress import LessonProgress
    from app.models.referral import Referral, ReferralReward
    from app.models.assessment import TestAttempt


class User(Base, TimestampMixin):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    telegram_id: Mapped[int] = mapped_column(
        BigInteger, unique=True, index=True, nullable=False
    )
    username: Mapped[Optional[str]] = mapped_column(String(64), index=True, nullable=True)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    phone_number: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)

    # One-time free course chosen by the user
    free_course_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("courses.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    free_course_claimed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    # Bonus free-course selection credits earned via 3-referral milestone
    extra_free_course_credits: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False
    )

    # Resume tracking
    last_lesson_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("lessons.id", ondelete="SET NULL"),
        nullable=True,
    )
    last_activity_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    is_blocked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Relationships
    free_course: Mapped[Optional["Course"]] = relationship(
        "Course", foreign_keys=[free_course_id], lazy="selectin"
    )
    last_lesson: Mapped[Optional["Lesson"]] = relationship(
        "Lesson", foreign_keys=[last_lesson_id], lazy="selectin"
    )
    unlocked_courses: Mapped[list["UserCourseUnlock"]] = relationship(
        "UserCourseUnlock",
        back_populates="user",
        cascade="all, delete-orphan",
        lazy="selectin",
    )
    subscriptions: Mapped[list["Subscription"]] = relationship(
        "Subscription",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    payments: Mapped[list["Payment"]] = relationship(
        "Payment",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    lesson_progress: Mapped[list["LessonProgress"]] = relationship(
        "LessonProgress",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    test_attempts: Mapped[list["TestAttempt"]] = relationship(
        "TestAttempt",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    referrals_sent: Mapped[list["Referral"]] = relationship(
        "Referral",
        foreign_keys="Referral.referrer_id",
        back_populates="referrer",
        cascade="all, delete-orphan",
    )
    referral_received: Mapped[Optional["Referral"]] = relationship(
        "Referral",
        foreign_keys="Referral.referred_user_id",
        back_populates="referred_user",
        uselist=False,
    )
    referral_rewards: Mapped[list["ReferralReward"]] = relationship(
        "ReferralReward",
        back_populates="user",
        cascade="all, delete-orphan",
    )


class UserCourseUnlock(Base):
    """Extra courses unlocked for a user (e.g., via referral milestone bonus)."""

    __tablename__ = "user_course_unlocks"
    __table_args__ = (
        UniqueConstraint("user_id", "course_id", name="uq_user_course_unlock"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    course_id: Mapped[int] = mapped_column(
        ForeignKey("courses.id", ondelete="CASCADE"), nullable=False, index=True
    )
    source: Mapped[str] = mapped_column(
        String(32), default="referral_bonus", nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    user: Mapped["User"] = relationship("User", back_populates="unlocked_courses")
    course: Mapped["Course"] = relationship("Course")
