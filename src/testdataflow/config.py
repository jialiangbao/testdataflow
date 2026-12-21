from __future__ import annotations

import os
from dataclasses import dataclass, replace
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parents[2]
load_dotenv(BASE_DIR / ".env")


def _bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    database_url: str = "sqlite:///./data/testdataflow.db"
    secret_key: str = "dev-secret-change-me"
    admin_username: str = "admin"
    admin_password: str = "admin123"
    session_cookie: str = "tdf_session"
    session_ttl_seconds: int = 7 * 24 * 3600
    cookie_secure: bool = False
    host: str = "127.0.0.1"
    port: int = 8000
    token_prefix: str = "tdf_"

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            database_url=os.getenv("TDF_DATABASE_URL", cls.database_url),
            secret_key=os.getenv("TDF_SECRET_KEY", cls.secret_key),
            admin_username=os.getenv("TDF_ADMIN_USERNAME", cls.admin_username),
            admin_password=os.getenv("TDF_ADMIN_PASSWORD", cls.admin_password),
            session_cookie=os.getenv("TDF_SESSION_COOKIE", cls.session_cookie),
            session_ttl_seconds=int(
                os.getenv("TDF_SESSION_TTL_SECONDS", str(cls.session_ttl_seconds))
            ),
            cookie_secure=_bool(os.getenv("TDF_COOKIE_SECURE"), cls.cookie_secure),
            host=os.getenv("TDF_HOST", cls.host),
            port=int(os.getenv("TDF_PORT", str(cls.port))),
        )

    def with_overrides(self, **kwargs: object) -> "Settings":
        return replace(self, **kwargs)
