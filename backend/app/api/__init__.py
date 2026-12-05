from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.deps import enforce_rate_limit
from app.api.routes import (
    auth,
    courses,
    dashboard,
    lessons,
    notifications,
    payments,
    referrals,
    subjects,
    system,
    tests,
    users,
    webhooks,
)

api_router = APIRouter(prefix="/api/v1", dependencies=[Depends(enforce_rate_limit)])

api_router.include_router(auth.router)
api_router.include_router(dashboard.router)
api_router.include_router(subjects.router)
api_router.include_router(courses.router)
api_router.include_router(lessons.router)
api_router.include_router(tests.router)
api_router.include_router(users.router)
api_router.include_router(referrals.router)
api_router.include_router(payments.router)
api_router.include_router(notifications.router)
api_router.include_router(system.router)
api_router.include_router(webhooks.router)
