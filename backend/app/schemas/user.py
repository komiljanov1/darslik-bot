from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class UserOut(BaseModel):
    id: int
    telegram_id: int
    username: Optional[str] = None
    full_name: str
    free_course_id: Optional[int] = None
    free_course_title: Optional[str] = None
    extra_free_course_credits: int = 0
    is_premium: bool = False
    premium_source: Optional[str] = None
    premium_started_at: Optional[datetime] = None
    premium_expires_at: Optional[datetime] = None
    completed_lessons_count: int = 0
    test_attempts_count: int = 0
    average_test_score: float = 0.0
    referrals_count: int = 0
    is_blocked: bool = False
    last_activity_at: Optional[datetime] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class UserTestAttemptSummary(BaseModel):
    id: int
    test_id: int
    test_title: str
    total_questions: int
    correct_answers: int
    wrong_answers: int
    score_percent: float
    completed_at: Optional[datetime] = None


class UserDetailOut(UserOut):
    unlocked_course_titles: list[str] = []
    recent_attempts: list[UserTestAttemptSummary] = []
