import pytest
from fastapi import FastAPI, Depends
from fastapi.testclient import TestClient
from sqlmodel import select
from app.db import get_session
from app.models.user import User, Role, UserRole
from app.core.security import hash_password, create_access_token
from app.core.deps import get_current_user, require_roles

test_app = FastAPI()


@test_app.get("/whoami")
def whoami(user: User = Depends(get_current_user)):
    return {"email": user.email}


@test_app.get("/admin-only")
def admin_only(user: User = Depends(get_current_user), _: None = Depends(require_roles("admin"))):
    return {"ok": True}


def _client(session):
    test_app.dependency_overrides[get_session] = lambda: session
    return TestClient(test_app)


def test_get_current_user_rejects_missing_token(session):
    client = _client(session)
    response = client.get("/whoami")
    assert response.status_code == 401
    test_app.dependency_overrides.clear()


def test_get_current_user_accepts_valid_token(session):
    user = User(email="a@example.com", hashed_password=hash_password("pw"))
    session.add(user)
    session.commit()
    session.refresh(user)
    token = create_access_token(user.id)
    client = _client(session)
    response = client.get("/whoami", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    assert response.json() == {"email": "a@example.com"}
    test_app.dependency_overrides.clear()


def test_require_roles_rejects_user_without_role(session):
    user = User(email="b@example.com", hashed_password=hash_password("pw"))
    session.add(user)
    session.commit()
    session.refresh(user)
    token = create_access_token(user.id)
    client = _client(session)
    response = client.get("/admin-only", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 403
    test_app.dependency_overrides.clear()


def test_require_roles_allows_user_with_role(session):
    user = User(email="c@example.com", hashed_password=hash_password("pw"))
    session.add(user)
    session.commit()
    session.refresh(user)
    role = session.exec(select(Role).where(Role.name == "admin")).first()
    if not role:
        role = Role(name="admin")
        session.add(role)
        session.commit()
        session.refresh(role)
    session.add(UserRole(user_id=user.id, role_id=role.id))
    session.commit()
    token = create_access_token(user.id)
    client = _client(session)
    response = client.get("/admin-only", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    test_app.dependency_overrides.clear()
