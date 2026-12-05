from __future__ import annotations

import hashlib
from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[3]
BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(str(ROOT_DIR / ".env"), str(BACKEND_DIR / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Application
    APP_NAME: str = "Darslik Edu Platform"
    ENVIRONMENT: str = "development"
    DEBUG: bool = False
    TZ: str = "Asia/Tashkent"

    # Database
    DATABASE_URL: str = "sqlite+aiosqlite:///./edu_local.db"

    # Telegram Bot
    BOT_TOKEN: str = ""
    BOT_USERNAME: str = "darslik_edu_bot"
    ADMIN_TELEGRAM_IDS: str = ""
    VIDEO_BACKUP_CHANNEL_ID: str = ""
    SUPPORT_USERNAME: str = "@edu_support_uz"
    RUN_BOT_IN_API: bool = False
    BOT_WEBHOOK_URL: str = ""
    RENDER_EXTERNAL_URL: str = ""
    BOT_WEBHOOK_SECRET: str = ""

    @property
    def effective_webhook_url(self) -> str:
        return (self.BOT_WEBHOOK_URL or self.RENDER_EXTERNAL_URL).strip().rstrip("/")

    @property
    def effective_webhook_secret(self) -> str:
        raw = self.BOT_WEBHOOK_SECRET.strip()
        if not raw:
            return ""
        # SHA-256 hex (0-9, a-f) is 100% compliant with Telegram's [A-Za-z0-9_-] rule
        # even when Render generateValue produces base64 characters like +, /, or =.
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    # Premium Pricing
    PREMIUM_PRICE_UZS: int = 60_000
    PREMIUM_DURATION_DAYS: int = 365

    # Security & JWT
    JWT_SECRET_KEY: str = "dev-insecure-change-me-in-production-at-least-32-chars"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 720
    ADMIN_DEFAULT_USERNAME: str = "admin"
    ADMIN_DEFAULT_PASSWORD: str = "AdminStrongPassword123!"
    ADMIN_DEFAULT_FULLNAME: str = "Bosh Administrator"

    # API & CORS
    BACKEND_HOST: str = "0.0.0.0"
    BACKEND_PORT: int = 8000
    PUBLIC_BASE_URL: str = "http://localhost:8000"
    CORS_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"

    # Payments (Click & Payme)
    PAYMENT_DEMO_MODE: bool = True
    CLICK_MERCHANT_ID: str = ""
    CLICK_SERVICE_ID: str = ""
    CLICK_MERCHANT_USER_ID: str = ""
    CLICK_SECRET_KEY: str = ""

    PAYME_MERCHANT_ID: str = ""
    PAYME_SECRET_KEY: str = ""
    PAYME_TEST_MODE: bool = True

    # Rate limiting
    API_RATE_LIMIT_PER_MINUTE: int = Field(default=120, ge=10)
    BOT_THROTTLE_SECONDS: float = Field(default=0.4, ge=0.0)

    # Backups
    BACKUP_DIR: str = str(BACKEND_DIR / "backups")

    @property
    def admin_telegram_id_set(self) -> set[int]:
        ids: set[int] = set()
        for raw in self.ADMIN_TELEGRAM_IDS.split(","):
            raw = raw.strip()
            if raw.lstrip("-").isdigit():
                ids.add(int(raw))
        return ids

    @property
    def backup_channel_id_int(self) -> int | None:
        raw = self.VIDEO_BACKUP_CHANNEL_ID.strip()
        if raw and raw.lstrip("-").isdigit():
            return int(raw)
        return None

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip().rstrip("/") for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def clean_bot_token(self) -> str:
        return self.BOT_TOKEN.strip()

    @property
    def is_click_configured(self) -> bool:
        return bool(
            self.CLICK_MERCHANT_ID.strip()
            and self.CLICK_SERVICE_ID.strip()
            and self.CLICK_SECRET_KEY.strip()
        )

    @property
    def is_payme_configured(self) -> bool:
        return bool(self.PAYME_MERCHANT_ID.strip() and self.PAYME_SECRET_KEY.strip())


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
