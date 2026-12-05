from __future__ import annotations

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
import jwt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.core.security import SlidingWindowRateLimiter, decode_access_token
from app.models.admin import AdminUser

bearer_scheme = HTTPBearer(auto_error=False)
api_rate_limiter = SlidingWindowRateLimiter(
    max_requests=settings.API_RATE_LIMIT_PER_MINUTE,
    window_seconds=60,
)


def get_client_ip(request: Request) -> str:
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


async def enforce_rate_limit(request: Request) -> None:
    ip = get_client_ip(request)
    allowed, retry_after = await api_rate_limiter.allow(f"ip:{ip}")
    if not allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"So‘rovlar limiti oshib ketdi. {retry_after} soniyadan keyin qayta urinib ko‘ring.",
            headers={"Retry-After": str(retry_after)},
        )


async def get_current_admin(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    session: AsyncSession = Depends(get_db),
) -> AdminUser:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Avtorizatsiya talab qilinadi.",
        )

    try:
        payload = decode_access_token(credentials.credentials)
        admin_id = int(payload.get("admin_id", 0))
    except (jwt.PyJWTError, ValueError, TypeError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token yaroqsiz yoki muddati tugagan.",
        )

    res = await session.execute(
        select(AdminUser).where(
            AdminUser.id == admin_id,
            AdminUser.is_active.is_(True),
        )
    )
    admin = res.scalar_one_or_none()
    if admin is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Administrator topilmadi yoki faol emas.",
        )
    return admin


async def require_superadmin(
    admin: AdminUser = Depends(get_current_admin),
) -> AdminUser:
    if admin.role != "superadmin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Bu amal faqat Bosh Administrator (superadmin) uchun ruxsat etilgan.",
        )
    return admin
