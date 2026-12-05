from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_client_ip, get_current_admin, require_superadmin
from app.core.database import get_db
from app.core.security import create_access_token, hash_password
from app.models.admin import AdminUser
from app.schemas.auth import AdminCreateRequest, AdminUserOut, LoginRequest, TokenResponse
from app.services.admin_service import authenticate_admin, record_audit_log

router = APIRouter(prefix="/auth", tags=["Autentifikatsiya"])


@router.post("/login", response_model=TokenResponse)
async def login(
    payload: LoginRequest,
    request: Request,
    session: AsyncSession = Depends(get_db),
) -> TokenResponse:
    admin = await authenticate_admin(session, payload.username, payload.password)
    if admin is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Login yoki parol noto‘g‘ri.",
        )

    token = create_access_token(
        subject=admin.username, admin_id=admin.id, role=admin.role
    )
    await record_audit_log(
        session=session,
        admin_user_id=admin.id,
        actor_name=admin.username,
        action="admin_login",
        entity_type="admin_user",
        entity_id=admin.id,
        ip_address=get_client_ip(request),
    )
    await session.commit()
    return TokenResponse(
        access_token=token,
        admin=AdminUserOut.model_validate(admin),
    )


@router.get("/me", response_model=AdminUserOut)
async def get_me(admin: AdminUser = Depends(get_current_admin)) -> AdminUserOut:
    return AdminUserOut.model_validate(admin)


@router.post("/admins", response_model=AdminUserOut, status_code=status.HTTP_201_CREATED)
async def create_admin(
    payload: AdminCreateRequest,
    request: Request,
    session: AsyncSession = Depends(get_db),
    current_admin: AdminUser = Depends(require_superadmin),
) -> AdminUserOut:
    exists = (
        await session.execute(
            select(AdminUser.id).where(AdminUser.username == payload.username.strip())
        )
    ).scalar_one_or_none()
    if exists is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Bu username allaqachon band.",
        )

    new_admin = AdminUser(
        username=payload.username.strip(),
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        role=payload.role,
        telegram_id=payload.telegram_id,
        is_active=True,
    )
    session.add(new_admin)
    await session.flush()

    await record_audit_log(
        session=session,
        admin_user_id=current_admin.id,
        actor_name=current_admin.username,
        action="create_admin",
        entity_type="admin_user",
        entity_id=new_admin.id,
        details={"username": new_admin.username, "role": new_admin.role},
        ip_address=get_client_ip(request),
    )
    await session.commit()
    return AdminUserOut.model_validate(new_admin)
