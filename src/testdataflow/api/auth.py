from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import User
from ..schemas import AuthMe, LoginIn, UserOut
from ..security import create_session_token, verify_password
from .deps import AuthContext, get_auth, get_db, get_settings

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=UserOut)
def login(
    payload: LoginIn,
    response: Response,
    db: Session = Depends(get_db),
    settings=Depends(get_settings),
) -> User:
    user = db.scalar(select(User).where(User.username == payload.username.strip()))
    if (
        user is None
        or not user.is_active
        or not verify_password(payload.password, user.password_hash)
    ):
        raise HTTPException(status_code=401, detail="Invalid username or password")
    token = create_session_token(user.id, settings)
    response.set_cookie(
        key=settings.session_cookie,
        value=token,
        max_age=settings.session_ttl_seconds,
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
        path="/",
    )
    return user


@router.post("/logout")
def logout(response: Response, settings=Depends(get_settings)) -> dict:
    response.delete_cookie(key=settings.session_cookie, path="/")
    return {"ok": True}


@router.get("/me", response_model=AuthMe)
def me(context: AuthContext = Depends(get_auth)) -> AuthMe:
    return AuthMe(
        user=UserOut.model_validate(context.user),
        scopes=context.scopes,
        source=context.source,  # type: ignore[arg-type]
    )
