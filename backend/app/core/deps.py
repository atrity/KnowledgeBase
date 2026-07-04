from fastapi import Depends, HTTPException, Header
from sqlmodel import Session, select
from app.db import get_session
from app.core.security import decode_access_token
from app.models.user import User, Role, UserRole


def get_current_user(
    authorization: str | None = Header(default=None),
    session: Session = Depends(get_session),
) -> User:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Not authenticated")
    token = authorization.removeprefix("Bearer ")
    try:
        payload = decode_access_token(token)
    except Exception as exc:
        raise HTTPException(status_code=401, detail="Invalid or expired token") from exc
    user = session.get(User, int(payload["sub"]))
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="User not found or inactive")
    return user


def get_user_roles(session: Session, user_id: int) -> set[str]:
    rows = session.exec(
        select(Role.name).join(UserRole, UserRole.role_id == Role.id).where(UserRole.user_id == user_id)
    ).all()
    return set(rows)


def require_roles(*role_names: str):
    def _check(
        user: User = Depends(get_current_user),
        session: Session = Depends(get_session),
    ) -> None:
        user_roles = get_user_roles(session, user.id)
        if not user_roles.intersection(role_names):
            raise HTTPException(status_code=403, detail="Insufficient permissions")

    return _check
