from app.models.page import Page, PageVersion
from app.models.user import User
from app.core.security import hash_password


def test_page_version_lifecycle_fields(session):
    author = User(email="author@example.com", hashed_password=hash_password("pw"))
    session.add(author)
    session.commit()
    session.refresh(author)

    page = Page(slug="getting-started", title="Getting Started", created_by=author.id)
    session.add(page)
    session.commit()
    session.refresh(page)

    version = PageVersion(
        page_id=page.id,
        content_html="<p>Hello</p>",
        status="draft",
        author_id=author.id,
        version_number=1,
    )
    session.add(version)
    session.commit()
    session.refresh(version)

    assert version.status == "draft"
    assert version.reviewer_id is None
    assert page.parent_id is None
    assert page.view_count == 0
