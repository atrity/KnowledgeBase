from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, Response, Cookie
from sqlmodel import Session, select
from app.db import get_session
from app.config import get_settings
from app.models.user import User
from app.models.token import RefreshToken
from app.core.deps import get_current_user, get_user_roles
from app.core.security import (
    verify_password,
    create_access_token,
    generate_refresh_token,
    hash_refresh_token,
)
from app.schemas.auth import LoginRequest, AccessTokenResponse

router = APIRouter(prefix="/auth", tags=["auth"])

REFRESH_COOKIE_NAME = "refresh_token"


def _as_aware_utc(value: datetime) -> datetime:
    """Postgres stores TIMESTAMP WITHOUT TIME ZONE, so values read back are
    naive even though they were written as UTC. Normalize before comparing."""
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


def _issue_refresh_token(session: Session, user_id: int, response: Response) -> None:
    settings = get_settings()
    raw_token = generate_refresh_token()
    expires_at = datetime.now(timezone.utc) + timedelta(days=settings.jwt_refresh_token_expire_days)
    session.add(RefreshToken(user_id=user_id, token_hash=hash_refresh_token(raw_token), expires_at=expires_at))
    session.commit()
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=raw_token,
        httponly=True,
        max_age=settings.jwt_refresh_token_expire_days * 24 * 60 * 60,
        samesite="lax",
    )


@router.post("/login", response_model=AccessTokenResponse)
def login(payload: LoginRequest, response: Response, session: Session = Depends(get_session)):
    user = session.exec(select(User).where(User.email == payload.email)).first()
    if not user or not user.is_active or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    _issue_refresh_token(session, user.id, response)
    return AccessTokenResponse(access_token=create_access_token(user.id))


@router.post("/refresh", response_model=AccessTokenResponse)
def refresh(
    response: Response,
    refresh_token: str | None = Cookie(default=None, alias=REFRESH_COOKIE_NAME),
    session: Session = Depends(get_session),
):
    if not refresh_token:
        raise HTTPException(status_code=401, detail="No refresh token provided")
    token_hash = hash_refresh_token(refresh_token)
    stored = session.exec(select(RefreshToken).where(RefreshToken.token_hash == token_hash)).first()
    if not stored or stored.revoked_at or _as_aware_utc(stored.expires_at) < datetime.now(timezone.utc):
        raise HTTPException(status_code=401, detail="Refresh token invalid or expired")
    stored.revoked_at = datetime.now(timezone.utc)
    session.add(stored)
    session.commit()
    _issue_refresh_token(session, stored.user_id, response)
    return AccessTokenResponse(access_token=create_access_token(stored.user_id))


@router.post("/logout")
def logout(
    response: Response,
    refresh_token: str | None = Cookie(default=None, alias=REFRESH_COOKIE_NAME),
    session: Session = Depends(get_session),
):
    if refresh_token:
        token_hash = hash_refresh_token(refresh_token)
        stored = session.exec(select(RefreshToken).where(RefreshToken.token_hash == token_hash)).first()
        if stored:
            stored.revoked_at = datetime.now(timezone.utc)
            session.add(stored)
            session.commit()
    response.delete_cookie(REFRESH_COOKIE_NAME)
    return {"detail": "Logged out"}


@router.get("/me")
def me(
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
):
    return {
        "id": user.id,
        "email": user.email,
        "roles": sorted(get_user_roles(session, user.id)),
    }
