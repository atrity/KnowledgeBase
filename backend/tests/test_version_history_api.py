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


def test_owner_can_list_all_versions_of_their_page(session):
    author = User(email="historyowner@example.com", hashed_password=hash_password("pw"))
    session.add(author)
    session.commit()
    session.refresh(author)
    role = session.exec(select(Role).where(Role.name == "editor")).first()
    if not role:
        role = Role(name="editor")
        session.add(role)
        session.commit()
        session.refresh(role)
    session.add(UserRole(user_id=author.id, role_id=role.id))
    session.commit()

    page = Page(slug="history-page", title="History", created_by=author.id)
    session.add(page)
    session.commit()
    session.refresh(page)
    session.add(PageVersion(page_id=page.id, content_html="<p>v1</p>", status="superseded", author_id=author.id, version_number=1))
    session.add(PageVersion(page_id=page.id, content_html="<p>v2</p>", status="published", author_id=author.id, version_number=2))
    session.commit()

    client = _client(session)
    response = client.get(
        f"/pages/{page.id}/versions", headers={"Authorization": f"Bearer {create_access_token(author.id)}"}
    )
    assert response.status_code == 200
    assert len(response.json()["versions"]) == 2
    app.dependency_overrides.clear()
