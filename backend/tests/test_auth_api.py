import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.db import get_session
from app.models.user import User, Role, UserRole
from app.core.security import hash_password, create_access_token


@pytest.fixture(autouse=True)
def _clear_dependency_overrides():
    try:
        yield
    finally:
        app.dependency_overrides.clear()


def _create_user(session, email="user@example.com", password="secret123"):
    user = User(email=email, hashed_password=hash_password(password))
    session.add(user)
    session.commit()
    session.refresh(user)
    return user


def _client_with_session(session):
    app.dependency_overrides[get_session] = lambda: session
    return TestClient(app)


def test_login_with_correct_credentials_returns_access_token(session):
    _create_user(session)
    client = _client_with_session(session)
    response = client.post("/auth/login", json={"email": "user@example.com", "password": "secret123"})
    assert response.status_code == 200
    assert "access_token" in response.json()
    assert "refresh_token" in response.cookies


def test_login_with_wrong_password_returns_401(session):
    _create_user(session)
    client = _client_with_session(session)
    response = client.post("/auth/login", json={"email": "user@example.com", "password": "wrong"})
    assert response.status_code == 401


def test_refresh_with_valid_cookie_returns_new_access_token(session):
    _create_user(session)
    client = _client_with_session(session)
    client.post("/auth/login", json={"email": "user@example.com", "password": "secret123"})
    response = client.post("/auth/refresh")
    assert response.status_code == 200
    assert "access_token" in response.json()


def test_logout_revokes_refresh_token(session):
    _create_user(session)
    client = _client_with_session(session)
    client.post("/auth/login", json={"email": "user@example.com", "password": "secret123"})
    raw_refresh_token = client.cookies.get("refresh_token")
    assert raw_refresh_token

    logout_response = client.post("/auth/logout")
    assert logout_response.status_code == 200

    # The client's cookie jar drops the cookie after logout's delete_cookie
    # response, so we must explicitly replay the captured raw token to
    # actually exercise the server-side `stored.revoked_at` check.
    client.cookies.set("refresh_token", raw_refresh_token)
    refresh_response = client.post("/auth/refresh")
    assert refresh_response.status_code == 401


def test_me_returns_current_user_with_roles(session):
    from sqlmodel import select

    user = _create_user(session, email="withroles@example.com")
    role = session.exec(select(Role).where(Role.name == "editor")).first()
    if not role:
        role = Role(name="editor")
        session.add(role)
        session.commit()
        session.refresh(role)
    session.add(UserRole(user_id=user.id, role_id=role.id))
    session.commit()
    client = _client_with_session(session)

    response = client.get(
        "/auth/me", headers={"Authorization": f"Bearer {create_access_token(user.id)}"}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["email"] == "withroles@example.com"
    assert body["roles"] == ["editor"]


def test_me_without_token_returns_401(session):
    client = _client_with_session(session)
    response = client.get("/auth/me")
    assert response.status_code == 401
