from fastapi.testclient import TestClient
from app.main import app
from app.db import get_session
from app.models.user import User
from app.models.page import Page, PageVersion
from app.core.security import hash_password


def _client(session):
    app.dependency_overrides[get_session] = lambda: session
    return TestClient(app)


def test_search_matches_word_stems_via_full_text_search(session):
    author = User(email="fts@example.com", hashed_password=hash_password("pw"))
    session.add(author)
    session.commit()
    session.refresh(author)
    page = Page(slug="running-guide", title="Running Guide", created_by=author.id)
    session.add(page)
    session.commit()
    session.refresh(page)
    session.add(
        PageVersion(
            page_id=page.id,
            content_html="<p>Tips for runners who are running marathons</p>",
            status="published",
            author_id=author.id,
            version_number=1,
        )
    )
    session.commit()

    client = _client(session)
    response = client.get("/pages/search", params={"q": "run"})
    assert response.status_code == 200
    slugs = [p["slug"] for p in response.json()["results"]]
    assert "running-guide" in slugs
    app.dependency_overrides.clear()
