from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select
from app.db import get_session
from app.core.deps import require_roles, get_user_roles
from app.core.security import hash_password
from app.models.user import User, Role, UserRole
from app.schemas.admin import CreateUserRequest, UpdateRolesRequest, UpdateUserRequest

router = APIRouter(prefix="/admin/users", tags=["admin"])


def _serialize_user(session: Session, user: User) -> dict:
    return {
        "id": user.id,
        "email": user.email,
        "is_active": user.is_active,
        "roles": sorted(get_user_roles(session, user.id)),
    }


def _get_or_create_role(session: Session, name: str) -> Role:
    role = session.exec(select(Role).where(Role.name == name)).first()
    if not role:
        role = Role(name=name)
        session.add(role)
        session.commit()
        session.refresh(role)
    return role


@router.get("")
def list_users(
    session: Session = Depends(get_session),
    _: None = Depends(require_roles("admin")),
):
    users = session.exec(select(User)).all()
    return {"users": [_serialize_user(session, user) for user in users]}


@router.post("", status_code=201)
def create_user(
    payload: CreateUserRequest,
    session: Session = Depends(get_session),
    _: None = Depends(require_roles("admin")),
):
    existing = session.exec(select(User).where(User.email == payload.email)).first()
    if existing:
        raise HTTPException(status_code=409, detail="Email already in use")
    user = User(email=payload.email, hashed_password=hash_password(payload.password))
    session.add(user)
    session.commit()
    session.refresh(user)
    for role_name in payload.roles:
        role = _get_or_create_role(session, role_name)
        session.add(UserRole(user_id=user.id, role_id=role.id))
    session.commit()
    return _serialize_user(session, user)


@router.patch("/{user_id}")
def update_user(
    user_id: int,
    payload: UpdateUserRequest,
    session: Session = Depends(get_session),
    _: None = Depends(require_roles("admin")),
):
    user = session.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if payload.email is not None:
        existing = session.exec(select(User).where(User.email == payload.email)).first()
        if existing and existing.id != user_id:
            raise HTTPException(status_code=409, detail="Email already in use")
        user.email = payload.email
    if payload.password is not None:
        user.hashed_password = hash_password(payload.password)
    if payload.is_active is not None:
        user.is_active = payload.is_active
    session.add(user)
    session.commit()
    session.refresh(user)
    return _serialize_user(session, user)


@router.patch("/{user_id}/roles")
def update_roles(
    user_id: int,
    payload: UpdateRolesRequest,
    session: Session = Depends(get_session),
    _: None = Depends(require_roles("admin")),
):
    user = session.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    existing_links = session.exec(select(UserRole).where(UserRole.user_id == user_id)).all()
    for link in existing_links:
        session.delete(link)
    session.commit()
    for role_name in payload.roles:
        role = _get_or_create_role(session, role_name)
        session.add(UserRole(user_id=user_id, role_id=role.id))
    session.commit()
    return _serialize_user(session, user)


@router.patch("/{user_id}/deactivate")
def deactivate_user(
    user_id: int,
    session: Session = Depends(get_session),
    _: None = Depends(require_roles("admin")),
):
    user = session.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    user.is_active = False
    session.add(user)
    session.commit()
    session.refresh(user)
    return _serialize_user(session, user)
