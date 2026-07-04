from fastapi.testclient import TestClient
from app.main import app
from app.db import get_session
from app.models.user import User
from app.core.security import hash_password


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
    app.dependency_overrides.clear()


def test_login_with_wrong_password_returns_401(session):
    _create_user(session)
    client = _client_with_session(session)
    response = client.post("/auth/login", json={"email": "user@example.com", "password": "wrong"})
    assert response.status_code == 401
    app.dependency_overrides.clear()


def test_refresh_with_valid_cookie_returns_new_access_token(session):
    _create_user(session)
    client = _client_with_session(session)
    client.post("/auth/login", json={"email": "user@example.com", "password": "secret123"})
    response = client.post("/auth/refresh")
    assert response.status_code == 200
    assert "access_token" in response.json()
    app.dependency_overrides.clear()


def test_logout_revokes_refresh_token(session):
    _create_user(session)
    client = _client_with_session(session)
    client.post("/auth/login", json={"email": "user@example.com", "password": "secret123"})
    logout_response = client.post("/auth/logout")
    assert logout_response.status_code == 200
    refresh_response = client.post("/auth/refresh")
    assert refresh_response.status_code == 401
    app.dependency_overrides.clear()
