from __future__ import annotations

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.services.user_service import get_or_create_user


@pytest.mark.asyncio
async def test_admin_api_auth_crud_and_security(
    api_client: AsyncClient, db_session: AsyncSession
) -> None:
    # Unauthenticated access blocked
    unauth = await api_client.get("/api/v1/dashboard")
    assert unauth.status_code == 401

    # Login
    login_res = await api_client.post(
        "/api/v1/auth/login",
        json={
            "username": settings.ADMIN_DEFAULT_USERNAME,
            "password": settings.ADMIN_DEFAULT_PASSWORD,
        },
    )
    assert login_res.status_code == 200
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Dashboard
    dash = await api_client.get("/api/v1/dashboard", headers=headers)
    assert dash.status_code == 200
    assert dash.json()["total_real_revenue_uzs"] == 0

    # Create Subject -> Course -> Lesson -> Test -> Question
    subj_res = await api_client.post(
        "/api/v1/subjects",
        headers=headers,
        json={"name": "Astronomiya", "icon": "🔭", "description": "Koinot sirlari"},
    )
    assert subj_res.status_code == 201
    subj_id = subj_res.json()["id"]

    course_res = await api_client.post(
        "/api/v1/courses",
        headers=headers,
        json={"subject_id": subj_id, "title": "Quyosh sistemasi", "is_free": False},
    )
    assert course_res.status_code == 201
    course_id = course_res.json()["id"]

    lesson_res = await api_client.post(
        "/api/v1/lessons",
        headers=headers,
        json={
            "course_id": course_id,
            "title": "Sayyoralar harakati",
            "order_num": 1,
            "telegram_file_id": "BAACAgIAAxkBAA_TEST_FILE_ID",
        },
    )
    assert lesson_res.status_code == 201
    assert lesson_res.json()["has_video"] is True

    # Export file_ids
    export_res = await api_client.get("/api/v1/lessons/file-ids/export", headers=headers)
    assert export_res.status_code == 200
    assert any(
        item["telegram_file_id"] == "BAACAgIAAxkBAA_TEST_FILE_ID"
        for item in export_res.json()
    )

    # User management: search + grant premium
    u, _ = await get_or_create_user(db_session, 99887766, "Sardorbek", "sardor_uz")
    await db_session.commit()

    users_res = await api_client.get("/api/v1/users?q=99887766", headers=headers)
    assert users_res.status_code == 200
    assert len(users_res.json()) == 1

    grant_res = await api_client.post(
        f"/api/v1/users/{u.id}/premium/grant",
        headers=headers,
        json={"days": 30, "notes": "Test grant"},
    )
    assert grant_res.status_code == 200

    # Backup + path traversal protection + audit logs
    b_res = await api_client.post("/api/v1/system/backups", headers=headers)
    assert b_res.status_code == 200
    filename = b_res.json()["filename"]

    dl_ok = await api_client.get(f"/api/v1/system/backups/{filename}", headers=headers)
    assert dl_ok.status_code == 200

    dl_bad = await api_client.get("/api/v1/system/backups/..%2F..%2Fetc%2Fpasswd", headers=headers)
    assert dl_bad.status_code == 404

    logs_res = await api_client.get("/api/v1/system/audit-logs", headers=headers)
    assert logs_res.status_code == 200
    actions = {item["action"] for item in logs_res.json()}
    assert {"admin_login", "create_subject", "create_course", "grant_premium", "create_backup"}.issubset(actions)


    # Test CRUD: create test + 4-option question via API
    t_res = await api_client.post(
        "/api/v1/tests",
        headers=headers,
        json={"course_id": course_id, "title": "Koinot testi", "pass_percentage": 75},
    )
    assert t_res.status_code == 201
    test_id = t_res.json()["id"]

    q_res = await api_client.post(
        f"/api/v1/tests/{test_id}/questions",
        headers=headers,
        json={
            "question_text": "Quyoshga eng yaqin sayyora qaysi?",
            "order_num": 1,
            "options": [
                {"option_label": "A", "option_text": "Merkuriy", "is_correct": True},
                {"option_label": "B", "option_text": "Venera", "is_correct": False},
                {"option_label": "C", "option_text": "Yer", "is_correct": False},
                {"option_label": "D", "option_text": "Mars", "is_correct": False},
            ],
        },
    )
    assert q_res.status_code == 201

    # Notifications & Referrals API endpoints
    notif_res = await api_client.post(
        "/api/v1/notifications",
        headers=headers,
        json={
            "title": "Yangi kurs",
            "message": "Astronomiya kursi qo'shildi!",
            "target_audience": "all",
            "notification_type": "new_course",
        },
    )
    assert notif_res.status_code == 201

    ref_ov = await api_client.get("/api/v1/referrals/overview", headers=headers)
    assert ref_ov.status_code == 200


@pytest.mark.asyncio
async def test_cloud_database_url_normalization_and_telegram_webhook_guard(
    api_client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from app.core.database import normalize_async_database_url

    norm_url, args = normalize_async_database_url(
        "postgres://user:pass@ep-cool-db.neon.tech/neondb?sslmode=require"
    )
    assert norm_url.startswith("postgresql+asyncpg://")
    assert "sslmode" not in norm_url
    assert args.get("ssl") == "require"

    monkeypatch.setattr(settings, "BOT_WEBHOOK_SECRET", "Abc+123/XYZ=")
    assert settings.effective_webhook_secret.isalnum()
    bad = await api_client.post(
        "/api/v1/webhooks/telegram",
        json={"update_id": 1},
        headers={"X-Telegram-Bot-Api-Secret-Token": "wrong"},
    )
    assert bad.status_code == 403
