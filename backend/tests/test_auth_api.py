import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.db import get_session
from app.models.user import User
from app.core.security import hash_password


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
