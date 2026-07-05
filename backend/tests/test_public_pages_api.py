from fastapi.testclient import TestClient
from app.main import app
from app.db import get_session
from app.models.user import User, Role, UserRole
from app.models.page import Page, PageVersion
from app.models.analytics import FailedSearchQuery
from app.core.security import hash_password


def _client(session):
    app.dependency_overrides[get_session] = lambda: session
    return TestClient(app)


def _published_page(session, slug="how-to-search", title="How to Search", content="<p>Use the search bar</p>"):
    author = User(email=f"{slug}@example.com", hashed_password=hash_password("pw"))
    session.add(author)
    session.commit()
    session.refresh(author)
    page = Page(slug=slug, title=title, created_by=author.id)
    session.add(page)
    session.commit()
    session.refresh(page)
    version = PageVersion(
        page_id=page.id, content_html=content, status="published", author_id=author.id, version_number=1
    )
    session.add(version)
    session.commit()
    return page


def test_get_published_page_by_slug_increments_view_count(session):
    page = _published_page(session)
    client = _client(session)
    response = client.get(f"/pages/{page.slug}")
    assert response.status_code == 200
    assert response.json()["page"]["view_count"] == 1
    app.dependency_overrides.clear()


def test_get_published_page_by_slug_returns_the_version_content(session):
    page = _published_page(session, content="<p>Real content</p><img src=\"http://example.com/pic.png\">")
    client = _client(session)
    response = client.get(f"/pages/{page.slug}")
    assert response.status_code == 200
    version = response.json()["version"]
    assert version.get("content_html") == "<p>Real content</p><img src=\"http://example.com/pic.png\">"
    app.dependency_overrides.clear()


def test_get_unpublished_page_returns_404(session):
    client = _client(session)
    response = client.get("/pages/does-not-exist")
    assert response.status_code == 404
    app.dependency_overrides.clear()


def test_search_finds_published_page_by_content(session):
    _published_page(session)
    client = _client(session)
    response = client.get("/pages/search", params={"q": "search bar"})
    assert response.status_code == 200
    assert len(response.json()["results"]) == 1
    app.dependency_overrides.clear()


def test_search_with_no_results_logs_failed_search(session):
    client = _client(session)
    response = client.get("/pages/search", params={"q": "totally nonexistent topic xyz"})
    assert response.status_code == 200
    assert response.json()["results"] == []
    logged = session.query(FailedSearchQuery).filter(
        FailedSearchQuery.query_text == "totally nonexistent topic xyz"
    ).first()
    assert logged is not None
    assert logged.result_count == 0
    app.dependency_overrides.clear()
