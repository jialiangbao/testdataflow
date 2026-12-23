from __future__ import annotations

from dataclasses import dataclass

from fastapi import Depends, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..i18n import LocalizedHTTPException as HTTPException
from ..models import ApiToken, User, utcnow
from ..security import decode_session_token, hash_api_token


@dataclass
class AuthContext:
    user: User
    scopes: list[str]
    source: str


def get_db(request: Request):
    session = request.app.state.db.SessionLocal()
    try:
        yield session
    finally:
        session.close()


def get_settings(request: Request):
    return request.app.state.settings


def resolve_auth(request: Request, db: Session) -> AuthContext | None:
    settings = request.app.state.settings
    authorization = request.headers.get("authorization")
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization.split(" ", 1)[1].strip()
        if not token:
            return None
        row = db.scalar(
            select(ApiToken).where(ApiToken.token_hash == hash_api_token(token))
        )
        if row is None or row.revoked_at is not None:
            return None
        user = db.get(User, row.user_id)
        if user is None or not user.is_active:
            return None
        row.last_used_at = utcnow()
        db.commit()
        return AuthContext(user=user, scopes=list(row.scopes or []), source="token")

    cookie = request.cookies.get(settings.session_cookie)
    if cookie:
        session = decode_session_token(cookie, settings)
        if session is not None:
            user_id, session_version = session
            user = db.get(User, user_id)
            if user is not None and user.is_active and user.session_version == session_version:
                return AuthContext(
                    user=user, scopes=["read", "write"], source="session"
                )
    return None


def get_auth(
    request: Request, db: Session = Depends(get_db)
) -> AuthContext:
    context = resolve_auth(request, db)
    if context is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return context


def require_scope(scope: str):
    def dependency(context: AuthContext = Depends(get_auth)) -> AuthContext:
        if scope not in context.scopes:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"API token is missing the '{scope}' scope",
                message="API Key 缺少 {scope} 权限", parameters={"scope": scope},
            )
        return context

    return dependency
