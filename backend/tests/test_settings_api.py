from fastapi.testclient import TestClient
from sqlmodel import select

from app.main import app
from app.db import get_session
from app.models.user import User, Role, UserRole
from app.core.security import hash_password, create_access_token


def _client(session):
    app.dependency_overrides[get_session] = lambda: session
    return TestClient(app)


def _user_with_role(session, email, role_name):
    user = User(email=email, hashed_password=hash_password("pw"))
    session.add(user)
    session.commit()
    session.refresh(user)
    if role_name:
        role = session.exec(select(Role).where(Role.name == role_name)).first()
        if not role:
            role = Role(name=role_name)
            session.add(role)
            session.commit()
            session.refresh(role)
        session.add(UserRole(user_id=user.id, role_id=role.id))
        session.commit()
    return user


def test_get_site_settings_defaults_to_classic(session):
    client = _client(session)
    response = client.get("/settings/site")
    assert response.status_code == 200
    assert response.json() == {"public_theme": "classic"}
    app.dependency_overrides.clear()


def test_admin_can_update_theme_and_public_reads_it_back(session):
    admin = _user_with_role(session, "settings-admin@example.com", "admin")
    client = _client(session)
    response = client.put(
        "/settings/site",
        json={"public_theme": "klevu"},
        headers={"Authorization": f"Bearer {create_access_token(admin.id)}"},
    )
    assert response.status_code == 200
    assert client.get("/settings/site").json() == {"public_theme": "klevu"}
    app.dependency_overrides.clear()


def test_non_admin_cannot_update_theme(session):
    editor = _user_with_role(session, "settings-editor@example.com", "editor")
    client = _client(session)
    response = client.put(
        "/settings/site",
        json={"public_theme": "shi"},
        headers={"Authorization": f"Bearer {create_access_token(editor.id)}"},
    )
    assert response.status_code == 403
    app.dependency_overrides.clear()


def test_invalid_theme_rejected(session):
    admin = _user_with_role(session, "settings-admin2@example.com", "admin")
    client = _client(session)
    response = client.put(
        "/settings/site",
        json={"public_theme": "neon"},
        headers={"Authorization": f"Bearer {create_access_token(admin.id)}"},
    )
    assert response.status_code == 422
    app.dependency_overrides.clear()
