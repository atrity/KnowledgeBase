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


def test_version_history_is_public_and_excludes_draft_versions(session):
    author = User(email="history-author@example.com", hashed_password=hash_password("pw"))
    session.add(author)
    session.commit()
    session.refresh(author)
    reviewer = User(email="history-reviewer@example.com", hashed_password=hash_password("pw"))
    session.add(reviewer)
    session.commit()
    session.refresh(reviewer)

    page = Page(slug="history-page", title="History Page", created_by=author.id)
    session.add(page)
    session.commit()
    session.refresh(page)

    superseded = PageVersion(
        page_id=page.id, content_html="<p>v1</p>", status="superseded",
        author_id=author.id, reviewer_id=reviewer.id, version_number=1,
    )
    published = PageVersion(
        page_id=page.id, content_html="<p>v2</p>", status="published",
        author_id=author.id, reviewer_id=reviewer.id, version_number=2,
    )
    draft = PageVersion(
        page_id=page.id, content_html="<p>v3</p>", status="draft",
        author_id=author.id, version_number=3,
    )
    session.add(superseded)
    session.add(published)
    session.add(draft)
    session.commit()

    client = _client(session)
    response = client.get(f"/pages/{page.id}/version-history")
    assert response.status_code == 200
    history = response.json()["version_history"]
    assert len(history) == 2
    version_numbers = {entry["version_number"] for entry in history}
    assert version_numbers == {1, 2}
    for entry in history:
        assert entry["published_by"] == "history-reviewer@example.com"
    app.dependency_overrides.clear()


def test_version_history_published_by_is_none_when_no_reviewer(session):
    author = User(email="no-reviewer-author@example.com", hashed_password=hash_password("pw"))
    session.add(author)
    session.commit()
    session.refresh(author)

    page = Page(slug="no-reviewer-page", title="No Reviewer Page", created_by=author.id)
    session.add(page)
    session.commit()
    session.refresh(page)

    published = PageVersion(
        page_id=page.id, content_html="<p>v1</p>", status="published",
        author_id=author.id, version_number=1,
    )
    session.add(published)
    session.commit()

    client = _client(session)
    response = client.get(f"/pages/{page.id}/version-history")
    assert response.status_code == 200
    history = response.json()["version_history"]
    assert history[0]["published_by"] is None
    app.dependency_overrides.clear()


def test_version_history_404_for_nonexistent_page(session):
    client = _client(session)
    response = client.get("/pages/999999/version-history")
    assert response.status_code == 404
    app.dependency_overrides.clear()
