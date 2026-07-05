from fastapi.testclient import TestClient
from sqlmodel import select
from app.main import app
from app.db import get_session
from app.models.user import User, Role, UserRole
from app.models.page import Page, PageVersion
from app.models.analytics import FailedSearchQuery
from app.core.security import hash_password, create_access_token


def _client(session):
    app.dependency_overrides[get_session] = lambda: session
    return TestClient(app)


def _admin(session):
    user = User(email="reportadmin@example.com", hashed_password=hash_password("pw"))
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


def _published_page(session, slug="rated-page"):
    author = User(email=f"{slug}@example.com", hashed_password=hash_password("pw"))
    session.add(author)
    session.commit()
    session.refresh(author)
    page = Page(slug=slug, title="Rated Page", created_by=author.id)
    session.add(page)
    session.commit()
    session.refresh(page)
    session.add(
        PageVersion(page_id=page.id, content_html="<p>x</p>", status="published", author_id=author.id, version_number=1)
    )
    session.commit()
    return page


def test_submit_rating_and_view_in_admin_report(session):
    page = _published_page(session)
    admin = _admin(session)
    client = _client(session)

    rate_response = client.post(f"/pages/{page.slug}/rating", json={"score": 4, "session_id": "sess-1"})
    assert rate_response.status_code == 200

    report_response = client.get(
        "/admin/reports/pages", headers={"Authorization": f"Bearer {create_access_token(admin.id)}"}
    )
    assert report_response.status_code == 200
    report_row = next(row for row in report_response.json()["pages"] if row["slug"] == page.slug)
    assert report_row["rating_count"] == 1
    assert report_row["average_rating"] == 4.0
    app.dependency_overrides.clear()


def test_failed_searches_report_sorted_by_frequency(session):
    session.add(FailedSearchQuery(query_text="rare topic", result_count=0))
    session.add(FailedSearchQuery(query_text="common gap", result_count=0))
    session.add(FailedSearchQuery(query_text="common gap", result_count=0))
    session.commit()
    admin = _admin(session)
    client = _client(session)
    response = client.get(
        "/admin/reports/failed-searches", headers={"Authorization": f"Bearer {create_access_token(admin.id)}"}
    )
    assert response.status_code == 200
    top = response.json()["failed_searches"][0]
    assert top["query_text"] == "common gap"
    assert top["frequency"] == 2
    app.dependency_overrides.clear()
