from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import ApiToken, utcnow
from ..schemas import TokenCreate, TokenCreated, TokenOut
from ..security import decrypt_token_secret, encrypt_token_secret, generate_api_token
from .deps import AuthContext, get_auth, get_db, get_settings, require_scope

router = APIRouter(prefix="/tokens", tags=["tokens"])


@router.get("", response_model=list[TokenOut])
def list_tokens(
    db: Session = Depends(get_db),
    context: AuthContext = Depends(require_scope("read")),
) -> list[ApiToken]:
    query = select(ApiToken).where(ApiToken.revoked_at.is_(None))
    if context.user.role != "admin":
        query = query.where(ApiToken.user_id == context.user.id)
    return list(db.scalars(query.order_by(ApiToken.id.desc())))


@router.post("", response_model=TokenCreated, status_code=201)
def create_token(
    payload: TokenCreate,
    db: Session = Depends(get_db),
    settings=Depends(get_settings),
    context: AuthContext = Depends(require_scope("write")),
) -> TokenCreated:
    scopes = list(dict.fromkeys(payload.scopes))
    if not scopes:
        raise HTTPException(status_code=400, detail="At least one scope is required")
    secret, prefix, token_hash = generate_api_token(settings.token_prefix)
    row = ApiToken(
        user_id=context.user.id,
        name=payload.name.strip(),
        token_prefix=prefix,
        token_hash=token_hash,
        secret_encrypted=encrypt_token_secret(secret, settings),
        scopes=scopes,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return TokenCreated(
        id=row.id,
        user_id=row.user_id,
        name=row.name,
        token_prefix=row.token_prefix,
        scopes=row.scopes,
        created_at=row.created_at,
        last_used_at=row.last_used_at,
        revoked_at=row.revoked_at,
        token=secret,
    )


@router.get("/{token_id}/secret")
def get_token_secret(
    token_id: int,
    response: Response,
    db: Session = Depends(get_db),
    settings=Depends(get_settings),
    context: AuthContext = Depends(get_auth),
) -> dict:
    if context.source != "session":
        raise HTTPException(status_code=403, detail="请登录后复制密钥")
    row = db.get(ApiToken, token_id)
    if row is None or row.revoked_at is not None:
        raise HTTPException(status_code=404, detail="密钥不存在或已撤销")
    if row.user_id != context.user.id and context.user.role != "admin":
        raise HTTPException(status_code=403, detail="不能复制其他用户的密钥")
    secret = decrypt_token_secret(row.secret_encrypted, settings)
    if secret is None:
        raise HTTPException(status_code=409, detail="此密钥未保存可恢复副本，请新建密钥替换")
    response.headers["Cache-Control"] = "no-store"
    return {"token": secret}


@router.delete("/{token_id}")
def revoke_token(
    token_id: int,
    db: Session = Depends(get_db),
    context: AuthContext = Depends(require_scope("write")),
) -> dict:
    row = db.get(ApiToken, token_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Token not found")
    if row.user_id != context.user.id and context.user.role != "admin":
        raise HTTPException(status_code=403, detail="Cannot revoke another user's token")
    if row.revoked_at is None:
        row.revoked_at = utcnow()
        db.commit()
    return {"ok": True}
