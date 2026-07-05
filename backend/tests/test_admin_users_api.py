from fastapi.testclient import TestClient
from sqlmodel import select
from app.main import app
from app.db import get_session
from app.models.user import User, Role, UserRole
from app.core.security import hash_password, create_access_token


def _client(session):
    app.dependency_overrides[get_session] = lambda: session
    return TestClient(app)


def _admin(session):
    user = User(email="root@example.com", hashed_password=hash_password("pw"))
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
    return user


def _auth(user):
    return {"Authorization": f"Bearer {create_access_token(user.id)}"}


def test_admin_can_create_user_with_roles(session):
    admin = _admin(session)
    client = _client(session)
    response = client.post(
        "/admin/users",
        json={"email": "newbie@example.com", "password": "pw12345", "roles": ["editor"]},
        headers=_auth(admin),
    )
    assert response.status_code == 201
    assert response.json()["roles"] == ["editor"]
    app.dependency_overrides.clear()


def test_admin_can_update_user_roles(session):
    admin = _admin(session)
    client = _client(session)
    create_response = client.post(
        "/admin/users",
        json={"email": "mover@example.com", "password": "pw12345", "roles": ["editor"]},
        headers=_auth(admin),
    )
    user_id = create_response.json()["id"]
    update_response = client.patch(
        f"/admin/users/{user_id}/roles", json={"roles": ["editor", "reviewer"]}, headers=_auth(admin)
    )
    assert update_response.status_code == 200
    assert set(update_response.json()["roles"]) == {"editor", "reviewer"}
    app.dependency_overrides.clear()


def test_admin_can_deactivate_user(session):
    admin = _admin(session)
    client = _client(session)
    create_response = client.post(
        "/admin/users",
        json={"email": "gone@example.com", "password": "pw12345", "roles": []},
        headers=_auth(admin),
    )
    user_id = create_response.json()["id"]
    response = client.patch(f"/admin/users/{user_id}/deactivate", headers=_auth(admin))
    assert response.status_code == 200
    assert response.json()["is_active"] is False
    app.dependency_overrides.clear()


def test_non_admin_cannot_list_users(session):
    from app.core.security import hash_password as hp

    user = User(email="plain2@example.com", hashed_password=hp("pw"))
    session.add(user)
    session.commit()
    session.refresh(user)
    client = _client(session)
    response = client.get("/admin/users", headers=_auth(user))
    assert response.status_code == 403
    app.dependency_overrides.clear()


def test_admin_can_update_user_email(session):
    admin = _admin(session)
    client = _client(session)
    create_response = client.post(
        "/admin/users",
        json={"email": "oldmail@example.com", "password": "pw12345", "roles": []},
        headers=_auth(admin),
    )
    user_id = create_response.json()["id"]
    response = client.patch(
        f"/admin/users/{user_id}", json={"email": "newmail@example.com"}, headers=_auth(admin)
    )
    assert response.status_code == 200
    assert response.json()["email"] == "newmail@example.com"
    app.dependency_overrides.clear()


def test_admin_can_update_user_password(session):
    admin = _admin(session)
    client = _client(session)
    create_response = client.post(
        "/admin/users",
        json={"email": "changeme@example.com", "password": "oldpassword1", "roles": []},
        headers=_auth(admin),
    )
    user_id = create_response.json()["id"]
    response = client.patch(
        f"/admin/users/{user_id}", json={"password": "newpassword1"}, headers=_auth(admin)
    )
    assert response.status_code == 200

    login_response = client.post(
        "/auth/login", json={"email": "changeme@example.com", "password": "newpassword1"}
    )
    assert login_response.status_code == 200
    app.dependency_overrides.clear()


def test_admin_can_reactivate_user(session):
    admin = _admin(session)
    client = _client(session)
    create_response = client.post(
        "/admin/users",
        json={"email": "comeback@example.com", "password": "pw12345", "roles": []},
        headers=_auth(admin),
    )
    user_id = create_response.json()["id"]
    client.patch(f"/admin/users/{user_id}/deactivate", headers=_auth(admin))

    response = client.patch(f"/admin/users/{user_id}", json={"is_active": True}, headers=_auth(admin))
    assert response.status_code == 200
    assert response.json()["is_active"] is True
    app.dependency_overrides.clear()


def test_admin_cannot_update_email_to_one_already_in_use(session):
    admin = _admin(session)
    client = _client(session)
    client.post(
        "/admin/users",
        json={"email": "taken@example.com", "password": "pw12345", "roles": []},
        headers=_auth(admin),
    )
    create_response = client.post(
        "/admin/users",
        json={"email": "wants-taken@example.com", "password": "pw12345", "roles": []},
        headers=_auth(admin),
    )
    user_id = create_response.json()["id"]

    response = client.patch(f"/admin/users/{user_id}", json={"email": "taken@example.com"}, headers=_auth(admin))
    assert response.status_code == 409
    app.dependency_overrides.clear()
