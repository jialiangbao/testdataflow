from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException
from sqlalchemy import select

from . import __version__
from .api.router import api_router
from .config import Settings
from .db import Database
from .i18n import localized_http_error, localized_validation_error
from .models import User
from .security import hash_password
from .web import router as web_router

STATIC_DIR = Path(__file__).resolve().parent / "static"


def _bootstrap_admin(database: Database, settings: Settings) -> None:
    with database.SessionLocal() as session:
        if session.scalar(select(User.id).limit(1)) is None:
            session.add(
                User(
                    username=settings.admin_username,
                    display_name="Administrator",
                    password_hash=hash_password(settings.admin_password),
                    role="admin",
                    is_active=True,
                )
            )
            session.commit()


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    database = Database(settings.database_url)
    database.create_all()
    _bootstrap_admin(database, settings)

    app = FastAPI(
        title="TestDataFlow",
        version=__version__,
        description="Lightweight test data center: auth, API keys, cases and test runs (no case-run mapping).",
    )
    app.state.settings = settings
    app.state.db = database
    app.add_exception_handler(StarletteHTTPException, localized_http_error)
    app.add_exception_handler(RequestValidationError, localized_validation_error)
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
    app.include_router(api_router, prefix="/api/v1")
    app.include_router(web_router)

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok", "service": "testdataflow", "version": __version__}

    return app
