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


def _user_with_role(session, email, role_name):
    user = User(email=email, hashed_password=hash_password("pw"))
    session.add(user)
    session.commit()
    session.refresh(user)
    role = session.exec(select(Role).where(Role.name == role_name)).first()
    if not role:
        role = Role(name=role_name)
        session.add(role)
        session.commit()
        session.refresh(role)
    session.add(UserRole(user_id=user.id, role_id=role.id))
    session.commit()
    return user


def _pending_page(session, author):
    page = Page(slug="pending-page", title="Pending Page", created_by=author.id)
    session.add(page)
    session.commit()
    session.refresh(page)
    version = PageVersion(
        page_id=page.id, content_html="<p>draft</p>", status="pending_review", author_id=author.id, version_number=1
    )
    session.add(version)
    session.commit()
    session.refresh(version)
    return page, version


def _auth(user):
    return {"Authorization": f"Bearer {create_access_token(user.id)}"}


def _add_role(session, user, role_name):
    role = session.exec(select(Role).where(Role.name == role_name)).first()
    if not role:
        role = Role(name=role_name)
        session.add(role)
        session.commit()
        session.refresh(role)
    session.add(UserRole(user_id=user.id, role_id=role.id))
    session.commit()


def test_review_queue_excludes_own_submissions(session):
    reviewer_author = _user_with_role(session, "author@example.com", "reviewer")
    _add_role(session, reviewer_author, "editor")
    other_reviewer = _user_with_role(session, "reviewer@example.com", "reviewer")
    _pending_page(session, reviewer_author)
    client = _client(session)

    own_queue = client.get("/review/queue", headers=_auth(reviewer_author))
    assert own_queue.json()["queue"] == []

    other_queue = client.get("/review/queue", headers=_auth(other_reviewer))
    assert len(other_queue.json()["queue"]) == 1
    app.dependency_overrides.clear()


def test_reviewer_cannot_review_own_submission(session):
    reviewer = _user_with_role(session, "self@example.com", "reviewer")
    _add_role(session, reviewer, "editor")
    _, version = _pending_page(session, reviewer)
    client = _client(session)
    response = client.post(
        f"/review/{version.id}/reject", json={"comment": "no"}, headers=_auth(reviewer)
    )
    assert response.status_code == 403
    app.dependency_overrides.clear()


def test_reject_requires_comment_and_sets_status(session):
    author = _user_with_role(session, "author2@example.com", "editor")
    reviewer = _user_with_role(session, "reviewer2@example.com", "reviewer")
    _, version = _pending_page(session, author)
    client = _client(session)
    response = client.post(
        f"/review/{version.id}/reject", json={"comment": "needs work"}, headers=_auth(reviewer)
    )
    assert response.status_code == 200
    assert response.json()["version"]["status"] == "rejected"
    assert response.json()["version"]["reviewer_comment"] == "needs work"
    app.dependency_overrides.clear()


def test_edit_publish_promotes_version_and_supersedes_prior(session):
    author = _user_with_role(session, "author3@example.com", "editor")
    reviewer = _user_with_role(session, "reviewer3@example.com", "reviewer")
    page, version = _pending_page(session, author)
    client = _client(session)
    response = client.post(
        f"/review/{version.id}/edit-publish",
        json={"content_html": "<p>final</p>"},
        headers=_auth(reviewer),
    )
    assert response.status_code == 200
    assert response.json()["version"]["status"] == "published"
    assert "final" in response.json()["version"]["content_html"]
    app.dependency_overrides.clear()


def test_review_queue_includes_page_and_author_details(session):
    author = _user_with_role(session, "author4@example.com", "editor")
    reviewer = _user_with_role(session, "reviewer4@example.com", "reviewer")
    page, version = _pending_page(session, author)
    client = _client(session)

    response = client.get("/review/queue", headers=_auth(reviewer))
    assert response.status_code == 200
    item = response.json()["queue"][0]
    assert item["page_title"] == page.title
    assert item["page_slug"] == page.slug
    assert item["author_email"] == "author4@example.com"
    app.dependency_overrides.clear()


def test_get_review_detail_returns_enriched_version(session):
    author = _user_with_role(session, "author5@example.com", "editor")
    reviewer = _user_with_role(session, "reviewer5@example.com", "reviewer")
    page, version = _pending_page(session, author)
    client = _client(session)

    response = client.get(f"/review/{version.id}", headers=_auth(reviewer))
    assert response.status_code == 200
    item = response.json()["version"]
    assert item["id"] == version.id
    assert item["page_title"] == page.title
    assert item["page_slug"] == page.slug
    assert item["author_email"] == "author5@example.com"
    assert item["status"] == "pending_review"
    app.dependency_overrides.clear()


def test_get_review_detail_404_when_not_pending(session):
    author = _user_with_role(session, "author6@example.com", "editor")
    reviewer = _user_with_role(session, "reviewer6@example.com", "reviewer")
    page, version = _pending_page(session, author)
    client = _client(session)
    reject_response = client.post(
        f"/review/{version.id}/reject", json={"comment": "no"}, headers=_auth(reviewer)
    )
    assert reject_response.status_code == 200

    response = client.get(f"/review/{version.id}", headers=_auth(reviewer))
    assert response.status_code == 404
    app.dependency_overrides.clear()


def test_get_review_detail_403_for_own_submission(session):
    reviewer = _user_with_role(session, "self2@example.com", "reviewer")
    _add_role(session, reviewer, "editor")
    _, version = _pending_page(session, reviewer)
    client = _client(session)

    response = client.get(f"/review/{version.id}", headers=_auth(reviewer))
    assert response.status_code == 403
    app.dependency_overrides.clear()
