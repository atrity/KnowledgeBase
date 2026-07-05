from fastapi.testclient import TestClient
from sqlmodel import select
from app.main import app
from app.db import get_session
from app.models.user import User, Role, UserRole
from app.core.security import hash_password, create_access_token


def _editor(session):
    user = User(email="editor@example.com", hashed_password=hash_password("pw"))
    session.add(user)
    session.commit()
    session.refresh(user)
    role = session.exec(select(Role).where(Role.name == "editor")).first()
    if not role:
        role = Role(name="editor")
        session.add(role)
        session.commit()
        session.refresh(role)
    session.add(UserRole(user_id=user.id, role_id=role.id))
    session.commit()
    return user


def _client(session):
    app.dependency_overrides[get_session] = lambda: session
    return TestClient(app)


def _auth_headers(user):
    return {"Authorization": f"Bearer {create_access_token(user.id)}"}


def test_editor_can_create_page_with_draft_version(session):
    editor = _editor(session)
    client = _client(session)
    response = client.post(
        "/pages",
        json={"slug": "intro", "title": "Intro", "content_html": "<p>Draft</p>"},
        headers=_auth_headers(editor),
    )
    assert response.status_code == 201
    body = response.json()
    assert body["page"]["slug"] == "intro"
    assert body["version"]["status"] == "draft"
    app.dependency_overrides.clear()


def test_editor_can_update_draft_content(session):
    editor = _editor(session)
    client = _client(session)
    create_response = client.post(
        "/pages",
        json={"slug": "intro2", "title": "Intro2", "content_html": "<p>V1</p>"},
        headers=_auth_headers(editor),
    )
    page_id = create_response.json()["page"]["id"]
    update_response = client.put(
        f"/pages/{page_id}/draft",
        json={"content_html": "<p>V2</p>"},
        headers=_auth_headers(editor),
    )
    assert update_response.status_code == 200
    assert "V2" in update_response.json()["version"]["content_html"]
    app.dependency_overrides.clear()


def test_editor_can_submit_draft_for_review(session):
    editor = _editor(session)
    client = _client(session)
    create_response = client.post(
        "/pages",
        json={"slug": "intro3", "title": "Intro3", "content_html": "<p>V1</p>"},
        headers=_auth_headers(editor),
    )
    page_id = create_response.json()["page"]["id"]
    submit_response = client.post(f"/pages/{page_id}/submit", headers=_auth_headers(editor))
    assert submit_response.status_code == 200
    assert submit_response.json()["version"]["status"] == "pending_review"
    app.dependency_overrides.clear()


def test_non_editor_cannot_create_page(session):
    user = User(email="plain@example.com", hashed_password=hash_password("pw"))
    session.add(user)
    session.commit()
    session.refresh(user)
    client = _client(session)
    response = client.post(
        "/pages",
        json={"slug": "nope", "title": "Nope", "content_html": "<p>x</p>"},
        headers=_auth_headers(user),
    )
    assert response.status_code == 403
    app.dependency_overrides.clear()
