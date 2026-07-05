from fastapi.testclient import TestClient
from sqlmodel import select
from app.main import app
from app.db import get_session
from app.models.user import User, Role, UserRole
from app.models.page import Page, PageVersion
from app.core.security import hash_password, create_access_token


def _client(session):
    app.dependency_overrides[get_session] = lambda: session
    return TestClient(app)


def _admin(session):
    user = User(email="admin@example.com", hashed_password=hash_password("pw"))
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


def _reviewer(session):
    user = User(email="reviewer@example.com", hashed_password=hash_password("pw"))
    session.add(user)
    session.commit()
    session.refresh(user)
    role = session.exec(select(Role).where(Role.name == "reviewer")).first()
    if not role:
        role = Role(name="reviewer")
        session.add(role)
        session.commit()
        session.refresh(role)
    session.add(UserRole(user_id=user.id, role_id=role.id))
    session.commit()
    return user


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


def _auth(user):
    return {"Authorization": f"Bearer {create_access_token(user.id)}"}


def test_admin_can_publish_directly_bypassing_review(session):
    admin = _admin(session)
    page = Page(slug="direct-publish", title="Direct", created_by=admin.id)
    session.add(page)
    session.commit()
    session.refresh(page)
    version = PageVersion(
        page_id=page.id, content_html="<p>x</p>", status="draft", author_id=admin.id, version_number=1
    )
    session.add(version)
    session.commit()
    session.refresh(version)

    client = _client(session)
    response = client.post(f"/pages/{page.id}/publish-direct", headers=_auth(admin))
    assert response.status_code == 200
    assert response.json()["version"]["status"] == "published"
    app.dependency_overrides.clear()


def test_rollback_restores_superseded_version_immediately(session):
    admin = _admin(session)
    page = Page(slug="rollback-me", title="Rollback", created_by=admin.id)
    session.add(page)
    session.commit()
    session.refresh(page)
    old_version = PageVersion(
        page_id=page.id, content_html="<p>old</p>", status="superseded", author_id=admin.id, version_number=1
    )
    new_version = PageVersion(
        page_id=page.id, content_html="<p>new</p>", status="published", author_id=admin.id, version_number=2
    )
    session.add(old_version)
    session.add(new_version)
    session.commit()
    session.refresh(old_version)

    client = _client(session)
    response = client.post(f"/pages/{page.id}/rollback/{old_version.id}", headers=_auth(admin))
    assert response.status_code == 200
    assert response.json()["version"]["status"] == "published"
    assert response.json()["version"]["id"] == old_version.id
    app.dependency_overrides.clear()


def test_rollback_rejects_page_owner_who_is_only_an_editor(session):
    editor = _editor(session)
    page = Page(slug="owner-rollback-attempt", title="Owner Rollback", created_by=editor.id)
    session.add(page)
    session.commit()
    session.refresh(page)
    old_version = PageVersion(
        page_id=page.id, content_html="<p>old</p>", status="superseded", author_id=editor.id, version_number=1
    )
    new_version = PageVersion(
        page_id=page.id, content_html="<p>new</p>", status="published", author_id=editor.id, version_number=2
    )
    session.add(old_version)
    session.add(new_version)
    session.commit()
    session.refresh(old_version)

    client = _client(session)
    response = client.post(f"/pages/{page.id}/rollback/{old_version.id}", headers=_auth(editor))
    assert response.status_code == 403
    app.dependency_overrides.clear()


def test_rollback_allows_reviewer_who_does_not_own_the_page(session):
    editor = _editor(session)
    reviewer = _reviewer(session)
    page = Page(slug="reviewer-rollback", title="Reviewer Rollback", created_by=editor.id)
    session.add(page)
    session.commit()
    session.refresh(page)
    old_version = PageVersion(
        page_id=page.id, content_html="<p>old</p>", status="superseded", author_id=editor.id, version_number=1
    )
    new_version = PageVersion(
        page_id=page.id, content_html="<p>new</p>", status="published", author_id=editor.id, version_number=2
    )
    session.add(old_version)
    session.add(new_version)
    session.commit()
    session.refresh(old_version)

    client = _client(session)
    response = client.post(f"/pages/{page.id}/rollback/{old_version.id}", headers=_auth(reviewer))
    assert response.status_code == 200
    assert response.json()["version"]["status"] == "published"
    app.dependency_overrides.clear()
