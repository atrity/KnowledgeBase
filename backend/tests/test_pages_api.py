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


def _admin(session):
    user = User(email="admin-editor@example.com", hashed_password=hash_password("pw"))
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
    user = User(email="reviewer-editor@example.com", hashed_password=hash_password("pw"))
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


def test_pages_all_returns_every_page_with_computed_status(session):
    from app.models.page import PageVersion

    editor = _editor(session)
    client = _client(session)

    published = client.post(
        "/pages",
        json={"slug": "published-page", "title": "Published Page", "content_html": "<p>v1</p>"},
        headers=_auth_headers(editor),
    ).json()["page"]
    version = session.exec(
        select(PageVersion).where(PageVersion.page_id == published["id"])
    ).first()
    version.status = "published"
    session.add(version)
    session.commit()

    draft = client.post(
        "/pages",
        json={"slug": "draft-page", "title": "Draft Page", "content_html": "<p>draft</p>"},
        headers=_auth_headers(editor),
    ).json()["page"]

    child = client.post(
        "/pages",
        json={
            "slug": "child-page",
            "title": "Child Page",
            "content_html": "<p>child</p>",
            "parent_id": published["id"],
        },
        headers=_auth_headers(editor),
    ).json()["page"]

    response = client.get("/pages/all", headers=_auth_headers(editor))
    assert response.status_code == 200
    pages_by_slug = {p["slug"]: p for p in response.json()["pages"]}

    assert pages_by_slug["published-page"]["status"] == "published"
    assert pages_by_slug["draft-page"]["status"] == "draft"
    assert pages_by_slug["child-page"]["parent_id"] == published["id"]
    assert pages_by_slug["child-page"]["status"] == "draft"
    app.dependency_overrides.clear()


def test_pages_all_rejects_viewer_role(session):
    viewer = User(email="viewer@example.com", hashed_password=hash_password("pw"))
    session.add(viewer)
    session.commit()
    session.refresh(viewer)
    client = _client(session)

    response = client.get(
        "/pages/all", headers={"Authorization": f"Bearer {create_access_token(viewer.id)}"}
    )
    assert response.status_code == 403
    app.dependency_overrides.clear()


def test_admin_can_update_another_users_draft(session):
    editor = _editor(session)
    admin = _admin(session)
    client = _client(session)
    page = client.post(
        "/pages",
        json={"slug": "owned-by-editor", "title": "Owned", "content_html": "<p>v1</p>"},
        headers=_auth_headers(editor),
    ).json()["page"]

    response = client.put(
        f"/pages/{page['id']}/draft",
        json={"content_html": "<p>edited by admin</p>"},
        headers=_auth_headers(admin),
    )
    assert response.status_code == 200
    assert response.json()["version"]["content_html"] == "<p>edited by admin</p>"
    app.dependency_overrides.clear()


def test_reviewer_can_submit_another_users_draft(session):
    editor = _editor(session)
    reviewer = _reviewer(session)
    client = _client(session)
    page = client.post(
        "/pages",
        json={"slug": "owned-by-editor-2", "title": "Owned 2", "content_html": "<p>v1</p>"},
        headers=_auth_headers(editor),
    ).json()["page"]

    response = client.post(f"/pages/{page['id']}/submit", headers=_auth_headers(reviewer))
    assert response.status_code == 200
    assert response.json()["version"]["status"] == "pending_review"
    app.dependency_overrides.clear()


def test_editor_cannot_update_another_editors_draft(session):
    editor_a = _editor(session)
    editor_b = User(email="editor-b@example.com", hashed_password=hash_password("pw"))
    session.add(editor_b)
    session.commit()
    session.refresh(editor_b)
    editor_role = session.exec(select(Role).where(Role.name == "editor")).first()
    session.add(UserRole(user_id=editor_b.id, role_id=editor_role.id))
    session.commit()

    client = _client(session)
    page = client.post(
        "/pages",
        json={"slug": "owned-by-editor-3", "title": "Owned 3", "content_html": "<p>v1</p>"},
        headers=_auth_headers(editor_a),
    ).json()["page"]

    response = client.put(
        f"/pages/{page['id']}/draft",
        json={"content_html": "<p>should fail</p>"},
        headers=_auth_headers(editor_b),
    )
    assert response.status_code == 404
    app.dependency_overrides.clear()


def test_new_draft_clones_published_content(session):
    editor = _editor(session)
    client = _client(session)
    page = client.post(
        "/pages",
        json={"slug": "publish-then-edit", "title": "Publish Then Edit", "content_html": "<p>v1</p>"},
        headers=_auth_headers(editor),
    ).json()["page"]
    from app.models.page import PageVersion
    v1 = session.exec(select(PageVersion).where(PageVersion.page_id == page["id"])).first()
    v1.status = "published"
    session.add(v1)
    session.commit()

    response = client.post(f"/pages/{page['id']}/new-draft", headers=_auth_headers(editor))
    assert response.status_code == 201
    body = response.json()["version"]
    assert body["status"] == "draft"
    assert body["content_html"] == "<p>v1</p>"
    assert body["version_number"] == 2
    app.dependency_overrides.clear()


def test_new_draft_conflicts_when_active_draft_already_exists(session):
    editor = _editor(session)
    client = _client(session)
    page = client.post(
        "/pages",
        json={"slug": "already-has-draft", "title": "Already Has Draft", "content_html": "<p>v1</p>"},
        headers=_auth_headers(editor),
    ).json()["page"]

    response = client.post(f"/pages/{page['id']}/new-draft", headers=_auth_headers(editor))
    assert response.status_code == 409
    app.dependency_overrides.clear()


def test_new_draft_404_when_no_published_version(session):
    admin = _admin(session)
    from app.models.page import Page
    page = Page(slug="never-published", title="Never Published", created_by=admin.id)
    session.add(page)
    session.commit()
    session.refresh(page)

    client = _client(session)
    response = client.post(f"/pages/{page.id}/new-draft", headers=_auth_headers(admin))
    assert response.status_code == 404
    app.dependency_overrides.clear()


def test_submit_for_review_sets_submitted_at(session):
    editor = _editor(session)
    client = _client(session)
    page = client.post(
        "/pages",
        json={"slug": "submitted-at-check", "title": "Submitted At Check", "content_html": "<p>v1</p>"},
        headers=_auth_headers(editor),
    ).json()["page"]

    response = client.post(f"/pages/{page['id']}/submit", headers=_auth_headers(editor))
    assert response.status_code == 200
    assert response.json()["version"]["submitted_at"] is not None
    app.dependency_overrides.clear()


def test_pages_mine_returns_only_own_pages_with_computed_status(session):
    from app.models.page import PageVersion

    editor = _editor(session)
    other_editor = User(email="other-editor@example.com", hashed_password=hash_password("pw"))
    session.add(other_editor)
    session.commit()
    session.refresh(other_editor)
    editor_role = session.exec(select(Role).where(Role.name == "editor")).first()
    session.add(UserRole(user_id=other_editor.id, role_id=editor_role.id))
    session.commit()

    client = _client(session)

    own_page = client.post(
        "/pages",
        json={"slug": "my-own-page", "title": "My Own Page", "content_html": "<p>v1</p>"},
        headers=_auth_headers(editor),
    ).json()["page"]

    client.post(
        "/pages",
        json={"slug": "someone-elses-page", "title": "Someone Else's Page", "content_html": "<p>v1</p>"},
        headers=_auth_headers(other_editor),
    )

    response = client.get("/pages/mine", headers=_auth_headers(editor))
    assert response.status_code == 200
    pages = response.json()["pages"]
    slugs = [p["slug"] for p in pages]
    assert "my-own-page" in slugs
    assert "someone-elses-page" not in slugs
    own = next(p for p in pages if p["slug"] == "my-own-page")
    assert own["status"] == "draft"
    assert own["id"] == own_page["id"]
    app.dependency_overrides.clear()


def test_pages_mine_rejects_viewer_role(session):
    viewer = User(email="mine-viewer@example.com", hashed_password=hash_password("pw"))
    session.add(viewer)
    session.commit()
    session.refresh(viewer)
    client = _client(session)

    response = client.get("/pages/mine", headers={"Authorization": f"Bearer {create_access_token(viewer.id)}"})
    assert response.status_code == 403
    app.dependency_overrides.clear()


def test_update_page_details_updates_all_fields(session):
    editor = _editor(session)
    client = _client(session)
    page = client.post(
        "/pages",
        json={"slug": "old-slug", "title": "Old Title", "content_html": "<p>v1</p>"},
        headers=_auth_headers(editor),
    ).json()["page"]

    response = client.put(
        f"/pages/{page['id']}",
        json={
            "title": "New Title",
            "slug": "new-slug",
            "parent_id": None,
            "meta_title": "Meta Title",
            "meta_description": "Meta Description",
        },
        headers=_auth_headers(editor),
    )
    assert response.status_code == 200
    updated = response.json()["page"]
    assert updated["title"] == "New Title"
    assert updated["slug"] == "new-slug"
    assert updated["parent_id"] is None
    assert updated["meta_title"] == "Meta Title"
    assert updated["meta_description"] == "Meta Description"
    app.dependency_overrides.clear()


def test_update_page_details_404_for_nonexistent_page(session):
    editor = _editor(session)
    client = _client(session)

    response = client.put(
        "/pages/999999",
        json={"title": "Ghost", "slug": "ghost", "parent_id": None},
        headers=_auth_headers(editor),
    )
    assert response.status_code == 404
    app.dependency_overrides.clear()


def test_update_page_details_409_on_slug_collision_with_different_page(session):
    editor = _editor(session)
    client = _client(session)
    client.post(
        "/pages",
        json={"slug": "taken-slug", "title": "Taken", "content_html": "<p>v1</p>"},
        headers=_auth_headers(editor),
    )
    page = client.post(
        "/pages",
        json={"slug": "keep-updated", "title": "Keep Updated", "content_html": "<p>v1</p>"},
        headers=_auth_headers(editor),
    ).json()["page"]

    response = client.put(
        f"/pages/{page['id']}",
        json={"title": "Keep Updated", "slug": "taken-slug", "parent_id": None},
        headers=_auth_headers(editor),
    )
    assert response.status_code == 409
    app.dependency_overrides.clear()


def test_update_page_details_allows_keeping_own_slug(session):
    editor = _editor(session)
    client = _client(session)
    page = client.post(
        "/pages",
        json={"slug": "keep-updated", "title": "Keep Updated", "content_html": "<p>v1</p>"},
        headers=_auth_headers(editor),
    ).json()["page"]

    response = client.put(
        f"/pages/{page['id']}",
        json={"title": "Keep Updated Renamed", "slug": "keep-updated", "parent_id": None},
        headers=_auth_headers(editor),
    )
    assert response.status_code == 200
    assert response.json()["page"]["title"] == "Keep Updated Renamed"
    app.dependency_overrides.clear()


def test_update_page_details_404_for_non_owner_editor(session):
    editor_a = _editor(session)
    editor_b = User(email="editor-b-details@example.com", hashed_password=hash_password("pw"))
    session.add(editor_b)
    session.commit()
    session.refresh(editor_b)
    editor_role = session.exec(select(Role).where(Role.name == "editor")).first()
    session.add(UserRole(user_id=editor_b.id, role_id=editor_role.id))
    session.commit()

    client = _client(session)
    page = client.post(
        "/pages",
        json={"slug": "owned-by-a", "title": "Owned By A", "content_html": "<p>v1</p>"},
        headers=_auth_headers(editor_a),
    ).json()["page"]

    response = client.put(
        f"/pages/{page['id']}",
        json={"title": "Hijacked", "slug": "owned-by-a", "parent_id": None},
        headers=_auth_headers(editor_b),
    )
    assert response.status_code == 404
    app.dependency_overrides.clear()


def test_update_page_details_admin_can_edit_any_page(session):
    editor = _editor(session)
    admin = _admin(session)
    client = _client(session)
    page = client.post(
        "/pages",
        json={"slug": "editor-owned", "title": "Editor Owned", "content_html": "<p>v1</p>"},
        headers=_auth_headers(editor),
    ).json()["page"]

    response = client.put(
        f"/pages/{page['id']}",
        json={"title": "Admin Edited", "slug": "editor-owned", "parent_id": None},
        headers=_auth_headers(admin),
    )
    assert response.status_code == 200
    assert response.json()["page"]["title"] == "Admin Edited"
    app.dependency_overrides.clear()


def test_update_page_details_rejects_self_as_parent(session):
    editor = _editor(session)
    client = _client(session)
    page = client.post(
        "/pages",
        json={"slug": "self-parent-page", "title": "Self Parent Page", "content_html": "<p>v1</p>"},
        headers=_auth_headers(editor),
    ).json()["page"]

    response = client.put(
        f"/pages/{page['id']}",
        json={"title": "Self Parent Page", "slug": "self-parent-page", "parent_id": page["id"]},
        headers=_auth_headers(editor),
    )
    assert response.status_code == 400
    app.dependency_overrides.clear()


def test_update_page_details_rejects_descendant_as_parent(session):
    editor = _editor(session)
    client = _client(session)
    parent_page = client.post(
        "/pages",
        json={"slug": "cycle-parent", "title": "Cycle Parent", "content_html": "<p>v1</p>"},
        headers=_auth_headers(editor),
    ).json()["page"]
    child_page = client.post(
        "/pages",
        json={
            "slug": "cycle-child",
            "title": "Cycle Child",
            "content_html": "<p>v1</p>",
            "parent_id": parent_page["id"],
        },
        headers=_auth_headers(editor),
    ).json()["page"]

    response = client.put(
        f"/pages/{parent_page['id']}",
        json={"title": "Cycle Parent", "slug": "cycle-parent", "parent_id": child_page["id"]},
        headers=_auth_headers(editor),
    )
    assert response.status_code == 400
    app.dependency_overrides.clear()


def test_list_all_pages_includes_meta_fields(session):
    editor = _editor(session)
    client = _client(session)
    client.post(
        "/pages",
        json={
            "slug": "meta-all-page",
            "title": "Meta All Page",
            "content_html": "<p>v1</p>",
            "meta_title": "SEO Title",
            "meta_description": "SEO Description",
        },
        headers=_auth_headers(editor),
    )

    response = client.get("/pages/all", headers=_auth_headers(editor))
    assert response.status_code == 200
    pages = response.json()["pages"]
    page = next(p for p in pages if p["slug"] == "meta-all-page")
    assert page["meta_title"] == "SEO Title"
    assert page["meta_description"] == "SEO Description"
    app.dependency_overrides.clear()


def test_list_mine_pages_includes_meta_fields(session):
    editor = _editor(session)
    client = _client(session)
    client.post(
        "/pages",
        json={
            "slug": "meta-mine-page",
            "title": "Meta Mine Page",
            "content_html": "<p>v1</p>",
            "meta_title": "SEO Mine Title",
            "meta_description": "SEO Mine Description",
        },
        headers=_auth_headers(editor),
    )

    response = client.get("/pages/mine", headers=_auth_headers(editor))
    assert response.status_code == 200
    pages = response.json()["pages"]
    page = next(p for p in pages if p["slug"] == "meta-mine-page")
    assert page["meta_title"] == "SEO Mine Title"
    assert page["meta_description"] == "SEO Mine Description"
    app.dependency_overrides.clear()
