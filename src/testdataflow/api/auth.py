from __future__ import annotations

from fastapi import APIRouter, Depends, Response
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from ..i18n import LocalizedHTTPException as HTTPException
from ..models import User
from ..schemas import AuthMe, LoginIn, PasswordChange, ProfileUpdate, UserOut
from ..security import create_session_token, hash_password, verify_password
from .deps import AuthContext, get_auth, get_db, get_settings

router = APIRouter(prefix="/auth", tags=["auth"])


def session_auth(context: AuthContext = Depends(get_auth)) -> AuthContext:
    if context.source != "session":
        raise HTTPException(status_code=403, detail="请使用登录会话管理个人信息")
    return context


@router.patch("/me", response_model=UserOut)
def update_profile(
    payload: ProfileUpdate,
    context: AuthContext = Depends(session_auth),
    db: Session = Depends(get_db),
) -> User:
    context.user.display_name = payload.display_name or None
    context.user.email = payload.email or None
    db.commit()
    return context.user


@router.post("/password")
def change_password(
    payload: PasswordChange,
    response: Response,
    context: AuthContext = Depends(session_auth),
    db: Session = Depends(get_db),
    settings=Depends(get_settings),
) -> dict:
    user = context.user
    if not verify_password(payload.current_password, user.password_hash):
        raise HTTPException(status_code=400, detail="当前密码不正确")
    if payload.new_password != payload.confirm_password:
        raise HTTPException(status_code=400, detail="两次输入的新密码不一致")
    if payload.new_password == payload.current_password:
        raise HTTPException(status_code=400, detail="新密码不能与当前密码相同")
    changed = db.execute(
        update(User)
        .where(User.id == user.id, User.password_hash == user.password_hash)
        .values(password_hash=hash_password(payload.new_password), session_version=User.session_version + 1)
    )
    if changed.rowcount != 1:
        db.rollback()
        raise HTTPException(status_code=409, detail="账号信息已更新，请重新登录后重试")
    db.commit()
    response.delete_cookie(key=settings.session_cookie, path="/")
    return {"ok": True}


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
    token = create_session_token(user.id, settings, user.session_version)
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
