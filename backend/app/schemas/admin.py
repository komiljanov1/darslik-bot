from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field


class TopReferrerOut(BaseModel):
    user_id: int
    telegram_id: int
    full_name: str
    username: Optional[str] = None
    referral_count: int
    rewards_count: int


class ReferralRewardOut(BaseModel):
    id: int
    user_id: int
    user_full_name: str = ""
    user_telegram_id: Optional[int] = None
    milestone_count: int
    reward_type: str
    reward_value: int
    status: str
    notes: Optional[str] = None
    granted_at: datetime


class ReferralOverviewOut(BaseModel):
    total_referrals: int
    qualified_referrals: int
    total_rewards_granted: int
    bonus_premium_30d_count: int
    bonus_premium_90d_count: int
    bonus_extra_course_count: int
    top_referrers: list[TopReferrerOut] = []
    recent_rewards: list[ReferralRewardOut] = []


class ManualRewardRequest(BaseModel):
    user_id: int
    reward_type: str = Field(..., pattern="^(extra_free_course|premium_days)$")
    reward_value: int = Field(..., ge=1, le=3650)
    notes: str = Field(default="Admin tomonidan qo'lda berildi", max_length=500)


class DailyMetricPoint(BaseModel):
    date: str
    new_users: int
    revenue_uzs: int


class SubjectPopularityPoint(BaseModel):
    subject_id: int
    subject_name: str
    icon: str
    active_learners: int
    completed_lessons: int


class DashboardStatsOut(BaseModel):
    total_users: int
    today_new_users: int
    active_premium_users: int
    paid_premium_users: int
    bonus_premium_users: int
    free_course_claimers: int
    total_real_revenue_uzs: int
    total_demo_revenue_uzs: int
    active_subscriptions: int
    total_referrals: int
    total_test_attempts: int
    average_test_score: float
    total_lessons_completed: int
    daily_metrics: list[DailyMetricPoint] = []
    top_subjects: list[SubjectPopularityPoint] = []


class NotificationCreateRequest(BaseModel):
    title: str = Field(..., min_length=2, max_length=255)
    message: str = Field(..., min_length=2, max_length=4000)
    target_audience: str = Field(default="all", pattern="^(all|premium|free|single)$")
    notification_type: str = Field(
        default="announcement", pattern="^(announcement|new_course|reminder|system)$"
    )
    target_user_id: Optional[int] = None


class NotificationOut(BaseModel):
    id: int
    title: str
    message: str
    target_audience: str
    notification_type: str
    status: str
    target_user_id: Optional[int] = None
    total_recipients: int
    sent_count: int
    failed_count: int
    created_at: datetime
    sent_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class AuditLogOut(BaseModel):
    id: int
    admin_user_id: Optional[int] = None
    actor_name: str
    action: str
    entity_type: str
    entity_id: Optional[str] = None
    details: Optional[dict[str, Any]] = None
    ip_address: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}
