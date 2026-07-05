# Admin Page Management (Add Page + Edit Page) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Let admins see a full list of pages (any status), create a new page with HTML content under any parent, and edit the content of an existing page — all from `/admin/pages`.

**Architecture:** Backend adds one read endpoint (`GET /pages/all` with computed status), one write endpoint (`POST /pages/{id}/new-draft`), and relaxes two existing author-ownership checks so admins/reviewers can act on any page's draft. Frontend adds a reusable indented parent-page combobox, an Add Page modal, an Edit Page modal, and wires both into `AdminPagesView`.

**Tech Stack:** FastAPI + SQLModel + pytest (backend), Vue 3 `<script setup>` + Pinia + Vitest + `@vue/test-utils` (frontend). No new dependencies.

## Global Constraints

- Dependency management is Poetry only (backend); no bare pip/venv. Run backend commands from `backend/`.
- Backend tests require a real PostgreSQL database via `DATABASE_URL` in `backend/.env` — no mocks/sqlite. Run via `poetry run pytest`.
- No Alembic — schema changes (none needed here) would be picked up by `create_all()` on next `init_db()`.
- Frontend tests run via `npm test` (vitest) from `frontend/`.
- Editing an existing page is content-only — title, slug, parent, and tags are not editable after creation (explicit scope decision in the spec).
- Editors remain restricted to acting on drafts they authored; only admins and reviewers get the relaxed any-draft permission.
- Full spec: `docs/superpowers/specs/2026-07-05-admin-page-management-design.md`.

---

## Task 1: `GET /pages/all` endpoint

**Files:**
- Modify: `backend/app/api/pages.py` (add route; place after `list_published_pages`, e.g. after line 116)
- Test: `backend/tests/test_pages_api.py` (add new test functions at end of file)

**Interfaces:**
- Produces: `GET /pages/all` → `{"pages": [{"id": int, "slug": str, "title": str, "parent_id": int | None, "status": str}]}` where `status` is one of `"published"`, `"draft"`, `"pending_review"`, `"rejected"`, `"no_content"`. Role-gated to `editor`/`reviewer`/`admin`.
- Consumes: existing `_active_draft(session, page_id)` and `_published_version(session, page_id)` helpers already defined in `backend/app/api/pages.py`.

- [ ] **Step 1: Write the failing tests**

Append to `backend/tests/test_pages_api.py`:

```python
def test_pages_all_returns_every_page_with_computed_status(session):
    editor = _editor(session)
    client = _client(session)

    published = client.post(
        "/pages",
        json={"slug": "published-page", "title": "Published Page", "content_html": "<p>v1</p>"},
        headers=_auth_headers(editor),
    ).json()["page"]
    from app.models.page import PageVersion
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


def test_pages_all_rejects_viewer_role(session):
    from app.models.user import User
    from app.core.security import hash_password, create_access_token

    viewer = User(email="viewer@example.com", hashed_password=hash_password("pw"))
    session.add(viewer)
    session.commit()
    session.refresh(viewer)
    client = _client(session)

    response = client.get("/pages/all", headers={"Authorization": f"Bearer {create_access_token(viewer.id)}"})
    assert response.status_code == 403
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd backend && poetry run pytest tests/test_pages_api.py -k "pages_all" -v`
Expected: FAIL with `404 Not Found` (route doesn't exist yet) or `AssertionError` on status code.

- [ ] **Step 3: Implement the endpoint**

In `backend/app/api/pages.py`, add this route immediately after `list_published_pages` (after the closing of the function, before `@router.get("/search")`):

```python
@router.get("/all")
def list_all_pages(
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
    _: None = Depends(require_roles("editor", "reviewer", "admin")),
):
    pages = session.exec(select(Page)).all()
    result = []
    for page in pages:
        published = _published_version(session, page.id)
        if published is not None:
            status = "published"
        else:
            active = _active_draft(session, page.id)
            status = active.status if active is not None else "no_content"
        result.append(
            {
                "id": page.id,
                "slug": page.slug,
                "title": page.title,
                "parent_id": page.parent_id,
                "status": status,
            }
        )
    return {"pages": result}
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd backend && poetry run pytest tests/test_pages_api.py -k "pages_all" -v`
Expected: PASS (2 passed)

- [ ] **Step 5: Commit**

```bash
git add backend/app/api/pages.py backend/tests/test_pages_api.py
git commit -m "feat: add GET /pages/all endpoint with computed page status"
```

---

## Task 2: Relax author checks on `update_draft`, `submit_for_review`, `list_versions`

**Files:**
- Modify: `backend/app/api/pages.py:62-97` (`update_draft`, `submit_for_review`) and `~222-235` (`list_versions`)
- Test: `backend/tests/test_pages_api.py` and `backend/tests/test_version_history_api.py`

**Interfaces:**
- Consumes: `get_user_roles(session, user_id) -> set[str]` from `app/core/deps.py` (already imported in `pages.py`).
- Produces: no signature changes — same routes, same request/response shapes, just widened permission checks.

- [ ] **Step 1: Write the failing tests**

Append to `backend/tests/test_pages_api.py`. This needs an `_admin` and `_reviewer` helper mirroring `_editor` — add them right after `_editor`:

```python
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
```

Append to `backend/tests/test_version_history_api.py` (follow the existing `_client`/user-creation patterns already in that file):

```python
def test_reviewer_can_list_versions_of_a_page_they_do_not_own(session):
    author = User(email="historyauthor2@example.com", hashed_password=hash_password("pw"))
    session.add(author)
    session.commit()
    session.refresh(author)
    editor_role = session.exec(select(Role).where(Role.name == "editor")).first()
    if not editor_role:
        editor_role = Role(name="editor")
        session.add(editor_role)
        session.commit()
        session.refresh(editor_role)
    session.add(UserRole(user_id=author.id, role_id=editor_role.id))
    session.commit()

    reviewer = User(email="historyreviewer@example.com", hashed_password=hash_password("pw"))
    session.add(reviewer)
    session.commit()
    session.refresh(reviewer)
    reviewer_role = session.exec(select(Role).where(Role.name == "reviewer")).first()
    if not reviewer_role:
        reviewer_role = Role(name="reviewer")
        session.add(reviewer_role)
        session.commit()
        session.refresh(reviewer_role)
    session.add(UserRole(user_id=reviewer.id, role_id=reviewer_role.id))
    session.commit()

    page = Page(slug="reviewer-visibility", title="Reviewer Visibility", created_by=author.id)
    session.add(page)
    session.commit()
    session.refresh(page)
    version = PageVersion(page_id=page.id, content_html="<p>v1</p>", status="draft", author_id=author.id, version_number=1)
    session.add(version)
    session.commit()

    app.dependency_overrides[get_session] = lambda: session
    client = TestClient(app)
    response = client.get(
        f"/pages/{page.id}/versions",
        headers={"Authorization": f"Bearer {create_access_token(reviewer.id)}"},
    )
    assert response.status_code == 200
    assert len(response.json()["versions"]) == 1
```

- [ ] **Step 2: Run tests to verify they fail**

Run:
```bash
cd backend
poetry run pytest tests/test_pages_api.py -k "admin_can_update or reviewer_can_submit or editor_cannot_update" -v
poetry run pytest tests/test_version_history_api.py -k "reviewer_can_list_versions" -v
```
Expected: FAIL — the admin/reviewer tests get `404`/`403` instead of `200`; the editor-cannot test currently passes already (it's a regression guard, keep it).

- [ ] **Step 3: Implement the relaxed checks**

In `backend/app/api/pages.py`, update `update_draft` (originally lines 62-80):

```python
@router.put("/{page_id}/draft")
def update_draft(
    page_id: int,
    payload: UpdateDraftRequest,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
    _: None = Depends(require_roles("editor", "reviewer", "admin")),
):
    draft = _active_draft(session, page_id)
    roles = get_user_roles(session, user.id)
    if not draft or (draft.author_id != user.id and not ({"admin", "reviewer"} & roles)):
        raise HTTPException(status_code=404, detail="No editable draft found for this page")
    if draft.status not in ("draft", "rejected"):
        raise HTTPException(status_code=409, detail="Draft is not editable in its current status")
    draft.content_html = sanitize_html(payload.content_html)
    draft.status = "draft"
    session.add(draft)
    session.commit()
    session.refresh(draft)
    return {"version": draft}
```

Update `submit_for_review` (originally lines 83-97):

```python
@router.post("/{page_id}/submit")
def submit_for_review(
    page_id: int,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
    _: None = Depends(require_roles("editor", "reviewer", "admin")),
):
    draft = _active_draft(session, page_id)
    roles = get_user_roles(session, user.id)
    if not draft or (draft.author_id != user.id and not ({"admin", "reviewer"} & roles)) or draft.status not in ("draft", "rejected"):
        raise HTTPException(status_code=409, detail="No submittable draft found")
    draft.status = "pending_review"
    session.add(draft)
    session.commit()
    session.refresh(draft)
    return {"version": draft}
```

Update `list_versions`'s ownership check (the `if page.created_by != user.id and "admin" not in get_user_roles(...)` line):

```python
    roles = get_user_roles(session, user.id)
    if page.created_by != user.id and not ({"admin", "reviewer"} & roles):
        raise HTTPException(status_code=403, detail="Only the page owner or an admin can view version history")
```

- [ ] **Step 4: Run tests to verify they pass**

Run:
```bash
cd backend
poetry run pytest tests/test_pages_api.py -v
poetry run pytest tests/test_version_history_api.py -v
```
Expected: all PASS, including the pre-existing tests in both files (no regressions).

- [ ] **Step 5: Commit**

```bash
git add backend/app/api/pages.py backend/tests/test_pages_api.py backend/tests/test_version_history_api.py
git commit -m "feat: let admins and reviewers edit or submit any page's draft"
```

---

## Task 3: `POST /pages/{page_id}/new-draft` endpoint

**Files:**
- Modify: `backend/app/api/pages.py` (add route after `rollback`, i.e. after the function ending around line 187, before `@router.get("/{slug}")`)
- Test: `backend/tests/test_pages_api.py`

**Interfaces:**
- Produces: `POST /pages/{page_id}/new-draft` → `{"version": PageVersion}` (201). 404 if page doesn't exist or has no published version. 409 if an active draft-lineage version already exists.
- Consumes: `_active_draft`, `_published_version` helpers; `PageVersion` model from `app.models.page`.

- [ ] **Step 1: Write the failing tests**

Append to `backend/tests/test_pages_api.py`:

```python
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
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd backend && poetry run pytest tests/test_pages_api.py -k "new_draft" -v`
Expected: FAIL with 404 (route not found) for all three.

- [ ] **Step 3: Implement the endpoint**

In `backend/app/api/pages.py`, add after the `rollback` function (before `@router.get("/{slug}")`):

```python
@router.post("/{page_id}/new-draft", status_code=201)
def create_new_draft(
    page_id: int,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
    _: None = Depends(require_roles("editor", "reviewer", "admin")),
):
    page = session.get(Page, page_id)
    if not page:
        raise HTTPException(status_code=404, detail="Page not found")
    if _active_draft(session, page_id) is not None:
        raise HTTPException(status_code=409, detail="An active draft already exists for this page")
    published = _published_version(session, page_id)
    if published is None:
        raise HTTPException(status_code=404, detail="No published version to branch a new draft from")
    max_version = session.exec(
        select(func.max(PageVersion.version_number)).where(PageVersion.page_id == page_id)
    ).one()
    new_version = PageVersion(
        page_id=page_id,
        content_html=published.content_html,
        status="draft",
        author_id=user.id,
        version_number=(max_version or 0) + 1,
    )
    session.add(new_version)
    session.commit()
    session.refresh(new_version)
    return {"version": new_version}
```

`func` is already imported at the top of `backend/app/api/pages.py` (`from sqlalchemy import func, or_, text`) — no new import needed.

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd backend && poetry run pytest tests/test_pages_api.py -v`
Expected: all PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/app/api/pages.py backend/tests/test_pages_api.py
git commit -m "feat: add POST /pages/{id}/new-draft to branch a draft from a published page"
```

---

## Task 4: `pages` store — `allPages` + `fetchAllPages`

**Files:**
- Modify: `frontend/src/stores/pages.ts`
- Test: `frontend/src/stores/__tests__/pages.test.ts`

**Interfaces:**
- Produces: `PageSummary.status?: string`; `usePagesStore().allPages: PageSummary[]`; `usePagesStore().fetchAllPages(): Promise<void>`.
- Consumes: `apiClient.get("/pages/all")` → `{ data: { pages: PageSummary[] } }`.

- [ ] **Step 1: Write the failing test**

Add to `frontend/src/stores/__tests__/pages.test.ts` (inside the existing `describe("pages store", ...)` block):

```typescript
  it("fetchAllPages populates allPages from the API", async () => {
    (apiClient.get as any).mockResolvedValueOnce({
      data: {
        pages: [
          { id: 1, slug: "intro", title: "Intro", parent_id: null, status: "published" },
          { id: 2, slug: "intro-child", title: "Intro Child", parent_id: 1, status: "draft" },
        ],
      },
    });
    const store = usePagesStore();
    await store.fetchAllPages();
    expect(store.allPages).toHaveLength(2);
    expect(store.allPages[1].status).toBe("draft");
  });
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd frontend && npm test -- pages.test.ts`
Expected: FAIL with `store.fetchAllPages is not a function`.

- [ ] **Step 3: Implement**

In `frontend/src/stores/pages.ts`, update the `PageSummary` interface and state/actions:

```typescript
export interface PageSummary {
  id: number;
  slug: string;
  title: string;
  parent_id?: number | null;
  tags?: string[];
  meta_description?: string | null;
  status?: string;
}
```

```typescript
interface PagesState {
  tree: PageSummary[];
  allPages: PageSummary[];
  current: { page: PageDetail; version: PageVersionDetail } | null;
}

export const usePagesStore = defineStore("pages", {
  state: (): PagesState => ({ tree: [], allPages: [], current: null }),
```

Add alongside `fetchTree`:

```typescript
    async fetchAllPages() {
      const response = await apiClient.get("/pages/all");
      this.allPages = response.data.pages;
    },
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd frontend && npm test -- pages.test.ts`
Expected: PASS (all tests in file).

- [ ] **Step 5: Commit**

```bash
git add frontend/src/stores/pages.ts frontend/src/stores/__tests__/pages.test.ts
git commit -m "feat: add allPages/fetchAllPages to the pages store"
```

---

## Task 5: `editor` store — `parent_id`, `fetchVersions`, `createDraftFromPublished`

**Files:**
- Modify: `frontend/src/stores/editor.ts`
- Test: `frontend/src/stores/__tests__/editor.test.ts` (new file)

**Interfaces:**
- Produces: `CreatePagePayload.parent_id?: number | null`; `useEditorStore().fetchVersions(pageId: number): Promise<any[]>`; `useEditorStore().createDraftFromPublished(pageId: number): Promise<any>`.
- Consumes: `apiClient.get("/pages/{pageId}/versions")` → `{ data: { versions: [...] } }`; `apiClient.post("/pages/{pageId}/new-draft")` → `{ data: { version: {...} } }`.

- [ ] **Step 1: Write the failing tests**

Create `frontend/src/stores/__tests__/editor.test.ts`:

```typescript
import { describe, it, expect, vi, beforeEach } from "vitest";
import { createPinia, setActivePinia } from "pinia";
import { useEditorStore } from "../editor";
import { apiClient } from "../../api/client";

vi.mock("../../api/client", async () => {
  const actual = await vi.importActual<typeof import("../../api/client")>("../../api/client");
  return { ...actual, apiClient: { get: vi.fn(), post: vi.fn(), put: vi.fn() } };
});

describe("editor store", () => {
  beforeEach(() => setActivePinia(createPinia()));

  it("createPage passes parent_id through to the API", async () => {
    (apiClient.post as any).mockResolvedValueOnce({ data: { page: { id: 5 } } });
    const store = useEditorStore();
    await store.createPage({ slug: "child", title: "Child", content_html: "<p>hi</p>", parent_id: 3 });
    expect(apiClient.post).toHaveBeenCalledWith("/pages", expect.objectContaining({ parent_id: 3 }));
  });

  it("fetchVersions returns the versions array", async () => {
    (apiClient.get as any).mockResolvedValueOnce({ data: { versions: [{ id: 1, status: "draft" }] } });
    const store = useEditorStore();
    const versions = await store.fetchVersions(7);
    expect(apiClient.get).toHaveBeenCalledWith("/pages/7/versions");
    expect(versions).toEqual([{ id: 1, status: "draft" }]);
  });

  it("createDraftFromPublished posts to the new-draft endpoint", async () => {
    (apiClient.post as any).mockResolvedValueOnce({ data: { version: { id: 9, status: "draft", content_html: "<p>v1</p>" } } });
    const store = useEditorStore();
    const version = await store.createDraftFromPublished(7);
    expect(apiClient.post).toHaveBeenCalledWith("/pages/7/new-draft");
    expect(version.content_html).toBe("<p>v1</p>");
  });
});
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd frontend && npm test -- editor.test.ts`
Expected: FAIL — `fetchVersions`/`createDraftFromPublished` not functions; `parent_id` assertion fails since it's currently dropped from the payload... actually payload is passed as-is today, so the first test may already pass. Confirm by running; the other two must fail.

- [ ] **Step 3: Implement**

Replace `frontend/src/stores/editor.ts` in full:

```typescript
import { defineStore } from "pinia";
import { apiClient } from "../api/client";

interface CreatePagePayload {
  slug: string;
  title: string;
  content_html: string;
  parent_id?: number | null;
  meta_title?: string;
  meta_description?: string;
}

export const useEditorStore = defineStore("editor", {
  state: () => ({ currentPageId: null as number | null }),
  actions: {
    async createPage(payload: CreatePagePayload) {
      const response = await apiClient.post("/pages", payload);
      this.currentPageId = response.data.page.id;
      return response.data;
    },
    async updateDraft(pageId: number, contentHtml: string) {
      const response = await apiClient.put(`/pages/${pageId}/draft`, { content_html: contentHtml });
      return response.data;
    },
    async submitForReview(pageId: number) {
      const response = await apiClient.post(`/pages/${pageId}/submit`);
      return response.data;
    },
    async fetchVersions(pageId: number) {
      const response = await apiClient.get(`/pages/${pageId}/versions`);
      return response.data.versions;
    },
    async createDraftFromPublished(pageId: number) {
      const response = await apiClient.post(`/pages/${pageId}/new-draft`);
      return response.data.version;
    },
  },
});
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd frontend && npm test -- editor.test.ts`
Expected: PASS (3 passed).

- [ ] **Step 5: Commit**

```bash
git add frontend/src/stores/editor.ts frontend/src/stores/__tests__/editor.test.ts
git commit -m "feat: add fetchVersions/createDraftFromPublished to the editor store"
```

---

## Task 6: `ParentPageCombobox.vue`

**Files:**
- Create: `frontend/src/components/ParentPageCombobox.vue`
- Test: `frontend/src/components/__tests__/ParentPageCombobox.test.ts`

**Interfaces:**
- Consumes: `PageSummary` shape from Task 4 (`{ id, slug, title, parent_id }`).
- Produces: props `{ pages: PageSummary[]; modelValue: number | null }`; emits `update:modelValue` with `number | null`. Root element renders a text `input[data-testid="parent-combobox-input"]` and a dropdown of `div[data-testid="parent-combobox-option-<id>"]` (one per matching page) plus `div[data-testid="parent-combobox-option-none"]` for "no parent".

- [ ] **Step 1: Write the failing test**

Create `frontend/src/components/__tests__/ParentPageCombobox.test.ts`:

```typescript
import { describe, it, expect } from "vitest";
import { mount } from "@vue/test-utils";
import ParentPageCombobox from "../ParentPageCombobox.vue";

const pages = [
  { id: 1, slug: "getting-started", title: "Getting Started", parent_id: null },
  { id: 2, slug: "installation", title: "Installation", parent_id: 1 },
  { id: 3, slug: "billing", title: "Billing", parent_id: null },
];

describe("ParentPageCombobox", () => {
  it("shows indented options for child pages when the input is focused", async () => {
    const wrapper = mount(ParentPageCombobox, { props: { pages, modelValue: null } });
    await wrapper.find('[data-testid="parent-combobox-input"]').trigger("focus");
    expect(wrapper.find('[data-testid="parent-combobox-option-1"]').text()).toBe("Getting Started");
    expect(wrapper.find('[data-testid="parent-combobox-option-2"]').text()).toContain("Installation");
    expect(wrapper.find('[data-testid="parent-combobox-option-2"]').text()).not.toBe("Installation");
  });

  it("filters options by typed text", async () => {
    const wrapper = mount(ParentPageCombobox, { props: { pages, modelValue: null } });
    const input = wrapper.find('[data-testid="parent-combobox-input"]');
    await input.trigger("focus");
    await input.setValue("bill");
    expect(wrapper.find('[data-testid="parent-combobox-option-3"]').exists()).toBe(true);
    expect(wrapper.find('[data-testid="parent-combobox-option-1"]').exists()).toBe(false);
  });

  it("emits update:modelValue with the page id when an option is clicked", async () => {
    const wrapper = mount(ParentPageCombobox, { props: { pages, modelValue: null } });
    await wrapper.find('[data-testid="parent-combobox-input"]').trigger("focus");
    await wrapper.find('[data-testid="parent-combobox-option-2"]').trigger("click");
    expect(wrapper.emitted("update:modelValue")?.[0]).toEqual([2]);
  });

  it("emits null when the no-parent option is clicked", async () => {
    const wrapper = mount(ParentPageCombobox, { props: { pages, modelValue: 1 } });
    await wrapper.find('[data-testid="parent-combobox-input"]').trigger("focus");
    await wrapper.find('[data-testid="parent-combobox-option-none"]').trigger("click");
    expect(wrapper.emitted("update:modelValue")?.[0]).toEqual([null]);
  });
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd frontend && npm test -- ParentPageCombobox.test.ts`
Expected: FAIL — component file doesn't exist.

- [ ] **Step 3: Implement**

Create `frontend/src/components/ParentPageCombobox.vue`:

```vue
<script setup lang="ts">
import { ref, computed } from "vue";

interface PageOption {
  id: number;
  slug: string;
  title: string;
  parent_id?: number | null;
}

const props = defineProps<{ pages: PageOption[]; modelValue: number | null }>();
const emit = defineEmits<{ (e: "update:modelValue", value: number | null): void }>();

const isOpen = ref(false);
const filterText = ref("");

interface FlatOption {
  id: number;
  label: string;
  depth: number;
}

function depthOf(page: PageOption, byId: Map<number, PageOption>): number {
  let depth = 0;
  let current: PageOption | undefined = page;
  const seen = new Set<number>();
  while (current?.parent_id != null && !seen.has(current.id)) {
    seen.add(current.id);
    current = byId.get(current.parent_id);
    depth += 1;
  }
  return depth;
}

const flatOptions = computed<FlatOption[]>(() => {
  const byId = new Map(props.pages.map((p) => [p.id, p]));
  return props.pages
    .map((page) => ({
      id: page.id,
      depth: depthOf(page, byId),
      label: page.title,
    }))
    .sort((a, b) => a.depth - b.depth);
});

const filteredOptions = computed(() => {
  const query = filterText.value.trim().toLowerCase();
  if (!query) return flatOptions.value;
  return flatOptions.value.filter((option) => option.label.toLowerCase().includes(query));
});

function select(id: number | null) {
  emit("update:modelValue", id);
  isOpen.value = false;
  const selected = props.pages.find((p) => p.id === id);
  filterText.value = selected ? selected.title : "";
}

function onFocus() {
  isOpen.value = true;
}
</script>

<template>
  <div class="relative">
    <input
      data-testid="parent-combobox-input"
      v-model="filterText"
      type="text"
      placeholder="Search for a parent page..."
      class="border rounded px-3 py-2 w-full"
      @focus="onFocus"
    />
    <div v-if="isOpen" class="absolute z-10 bg-white border rounded w-full mt-1 max-h-64 overflow-auto">
      <div
        data-testid="parent-combobox-option-none"
        class="px-3 py-2 cursor-pointer hover:bg-gray-100"
        @click="select(null)"
      >
        (No parent — top-level category)
      </div>
      <div
        v-for="option in filteredOptions"
        :key="option.id"
        :data-testid="`parent-combobox-option-${option.id}`"
        class="px-3 py-2 cursor-pointer hover:bg-gray-100"
        @click="select(option.id)"
      >
        {{ "— ".repeat(option.depth) }}{{ option.label }}
      </div>
    </div>
  </div>
</template>
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd frontend && npm test -- ParentPageCombobox.test.ts`
Expected: PASS (4 passed).

- [ ] **Step 5: Commit**

```bash
git add frontend/src/components/ParentPageCombobox.vue frontend/src/components/__tests__/ParentPageCombobox.test.ts
git commit -m "feat: add searchable indented ParentPageCombobox component"
```

---

## Task 7: `AddPageModal.vue`

**Files:**
- Create: `frontend/src/components/AddPageModal.vue`
- Test: `frontend/src/components/__tests__/AddPageModal.test.ts`

**Interfaces:**
- Consumes: `ParentPageCombobox` (Task 6); `useEditorStore().createPage` and `.submitForReview` (Task 5); `RichTextEditor` (existing).
- Produces: props `{ pages: PageSummary[] }`; emits `close` (no payload) and `created` (no payload). Renders `input[data-testid="add-page-title"]`, `input[data-testid="add-page-slug"]`, `button[data-testid="add-page-save-draft"]`, `button[data-testid="add-page-submit-review"]`, `button[data-testid="add-page-cancel"]`.

- [ ] **Step 1: Write the failing test**

Create `frontend/src/components/__tests__/AddPageModal.test.ts`:

```typescript
import { describe, it, expect, vi, beforeEach } from "vitest";
import { mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import AddPageModal from "../AddPageModal.vue";
import { useEditorStore } from "../../stores/editor";

const pages = [{ id: 1, slug: "getting-started", title: "Getting Started", parent_id: null }];

describe("AddPageModal", () => {
  beforeEach(() => setActivePinia(createPinia()));

  it("auto-slugifies the title until the slug is manually edited", async () => {
    const wrapper = mount(AddPageModal, { props: { pages } });
    await wrapper.find('[data-testid="add-page-title"]').setValue("My New Page!");
    expect((wrapper.find('[data-testid="add-page-slug"]').element as HTMLInputElement).value).toBe("my-new-page");

    await wrapper.find('[data-testid="add-page-slug"]').setValue("custom-slug");
    await wrapper.find('[data-testid="add-page-title"]').setValue("Something Else Entirely");
    expect((wrapper.find('[data-testid="add-page-slug"]').element as HTMLInputElement).value).toBe("custom-slug");
  });

  it("calls createPage with the selected parent_id and emits created+close on Save Draft", async () => {
    const wrapper = mount(AddPageModal, { props: { pages } });
    const editorStore = useEditorStore();
    const createSpy = vi.spyOn(editorStore, "createPage").mockResolvedValue({ page: { id: 42 } });

    await wrapper.find('[data-testid="add-page-title"]').setValue("Child Page");
    await wrapper.find('[data-testid="parent-combobox-input"]').trigger("focus");
    await wrapper.find('[data-testid="parent-combobox-option-1"]').trigger("click");
    await wrapper.find('[data-testid="add-page-save-draft"]').trigger("click");
    await wrapper.vm.$nextTick();

    expect(createSpy).toHaveBeenCalledWith(expect.objectContaining({ title: "Child Page", parent_id: 1 }));
    expect(wrapper.emitted("created")).toBeTruthy();
    expect(wrapper.emitted("close")).toBeTruthy();
  });

  it("calls submitForReview after createPage when Submit for Review is clicked", async () => {
    const wrapper = mount(AddPageModal, { props: { pages } });
    const editorStore = useEditorStore();
    vi.spyOn(editorStore, "createPage").mockResolvedValue({ page: { id: 42 } });
    const submitSpy = vi.spyOn(editorStore, "submitForReview").mockResolvedValue({});

    await wrapper.find('[data-testid="add-page-title"]').setValue("Reviewed Page");
    await wrapper.find('[data-testid="add-page-submit-review"]').trigger("click");
    await wrapper.vm.$nextTick();

    expect(submitSpy).toHaveBeenCalledWith(42);
    expect(wrapper.emitted("created")).toBeTruthy();
  });

  it("emits close when Cancel is clicked", async () => {
    const wrapper = mount(AddPageModal, { props: { pages } });
    await wrapper.find('[data-testid="add-page-cancel"]').trigger("click");
    expect(wrapper.emitted("close")).toBeTruthy();
  });
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd frontend && npm test -- AddPageModal.test.ts`
Expected: FAIL — component file doesn't exist.

- [ ] **Step 3: Implement**

Create `frontend/src/components/AddPageModal.vue`:

```vue
<script setup lang="ts">
import { ref } from "vue";
import RichTextEditor from "./RichTextEditor.vue";
import ParentPageCombobox from "./ParentPageCombobox.vue";
import { useEditorStore } from "../stores/editor";

interface PageOption {
  id: number;
  slug: string;
  title: string;
  parent_id?: number | null;
}

defineProps<{ pages: PageOption[] }>();
const emit = defineEmits<{ (e: "close"): void; (e: "created"): void }>();

const editorStore = useEditorStore();

const title = ref("");
const slug = ref("");
const slugTouched = ref(false);
const parentId = ref<number | null>(null);
const metaTitle = ref("");
const metaDescription = ref("");
const content = ref("<p>Start writing...</p>");
const error = ref("");

function slugify(value: string): string {
  return value
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/(^-|-$)/g, "");
}

function onTitleInput() {
  if (!slugTouched.value) {
    slug.value = slugify(title.value);
  }
}

function onSlugInput() {
  slugTouched.value = true;
}

async function handleSaveDraft() {
  error.value = "";
  try {
    await editorStore.createPage({
      slug: slug.value,
      title: title.value,
      content_html: content.value,
      parent_id: parentId.value,
      meta_title: metaTitle.value || undefined,
      meta_description: metaDescription.value || undefined,
    });
    emit("created");
    emit("close");
  } catch (err) {
    error.value = "Failed to create page.";
  }
}

async function handleSubmitForReview() {
  error.value = "";
  try {
    const result = await editorStore.createPage({
      slug: slug.value,
      title: title.value,
      content_html: content.value,
      parent_id: parentId.value,
      meta_title: metaTitle.value || undefined,
      meta_description: metaDescription.value || undefined,
    });
    await editorStore.submitForReview(result.page.id);
    emit("created");
    emit("close");
  } catch (err) {
    error.value = "Failed to create and submit page.";
  }
}
</script>

<template>
  <div class="fixed inset-0 bg-black/40 flex items-center justify-center z-50">
    <div class="bg-white rounded-lg p-6 max-w-2xl w-full max-h-[90vh] overflow-auto flex flex-col gap-4">
      <h2 class="text-xl font-bold">Add Page</h2>
      <input
        data-testid="add-page-title"
        v-model="title"
        placeholder="Title"
        class="border rounded px-3 py-2"
        @input="onTitleInput"
      />
      <input
        data-testid="add-page-slug"
        v-model="slug"
        placeholder="URL slug"
        class="border rounded px-3 py-2"
        @input="onSlugInput"
      />
      <ParentPageCombobox v-model="parentId" :pages="pages" />
      <input v-model="metaTitle" placeholder="SEO title (optional)" class="border rounded px-3 py-2" />
      <textarea v-model="metaDescription" placeholder="SEO description (optional)" class="border rounded px-3 py-2"></textarea>
      <RichTextEditor v-model="content" />
      <p v-if="error" class="text-red-700">{{ error }}</p>
      <div class="flex gap-2 justify-end">
        <button type="button" data-testid="add-page-cancel" class="bg-gray-200 rounded px-4 py-2" @click="emit('close')">
          Cancel
        </button>
        <button type="button" data-testid="add-page-save-draft" class="bg-gray-200 rounded px-4 py-2" @click="handleSaveDraft">
          Save Draft
        </button>
        <button
          type="button"
          data-testid="add-page-submit-review"
          class="bg-blue-600 text-white rounded px-4 py-2"
          @click="handleSubmitForReview"
        >
          Submit for Review
        </button>
      </div>
    </div>
  </div>
</template>
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd frontend && npm test -- AddPageModal.test.ts`
Expected: PASS (4 passed).

- [ ] **Step 5: Commit**

```bash
git add frontend/src/components/AddPageModal.vue frontend/src/components/__tests__/AddPageModal.test.ts
git commit -m "feat: add AddPageModal component"
```

---

## Task 8: `EditPageModal.vue`

**Files:**
- Create: `frontend/src/components/EditPageModal.vue`
- Test: `frontend/src/components/__tests__/EditPageModal.test.ts`

**Interfaces:**
- Consumes: `useEditorStore().fetchVersions`, `.createDraftFromPublished`, `.updateDraft`, `.submitForReview` (Task 5); `RichTextEditor` (existing).
- Produces: props `{ page: { id: number; title: string; status: string } }`; emits `close`, `updated`. Renders `button[data-testid="edit-page-save-draft"]`, `button[data-testid="edit-page-submit-review"]`, `button[data-testid="edit-page-cancel"]`.

- [ ] **Step 1: Write the failing test**

Create `frontend/src/components/__tests__/EditPageModal.test.ts`:

```typescript
import { describe, it, expect, vi, beforeEach } from "vitest";
import { mount, flushPromises } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import EditPageModal from "../EditPageModal.vue";
import { useEditorStore } from "../../stores/editor";

describe("EditPageModal", () => {
  beforeEach(() => setActivePinia(createPinia()));

  it("loads the active draft's content when one exists", async () => {
    const editorStore = useEditorStore();
    vi.spyOn(editorStore, "fetchVersions").mockResolvedValue([
      { id: 1, status: "superseded", content_html: "<p>old</p>" },
      { id: 2, status: "draft", content_html: "<p>current draft</p>" },
    ]);
    const createDraftSpy = vi.spyOn(editorStore, "createDraftFromPublished");

    const wrapper = mount(EditPageModal, { props: { page: { id: 7, title: "Test Page", status: "draft" } } });
    await flushPromises();

    expect(createDraftSpy).not.toHaveBeenCalled();
    expect(wrapper.html()).toContain("current draft");
  });

  it("creates a new draft from published content when no active draft exists", async () => {
    const editorStore = useEditorStore();
    vi.spyOn(editorStore, "fetchVersions").mockResolvedValue([
      { id: 1, status: "published", content_html: "<p>live content</p>" },
    ]);
    vi.spyOn(editorStore, "createDraftFromPublished").mockResolvedValue({
      id: 2,
      status: "draft",
      content_html: "<p>live content</p>",
    });

    const wrapper = mount(EditPageModal, { props: { page: { id: 7, title: "Test Page", status: "published" } } });
    await flushPromises();

    expect(editorStore.createDraftFromPublished).toHaveBeenCalledWith(7);
    expect(wrapper.html()).toContain("live content");
  });

  it("saves via updateDraft and emits updated+close", async () => {
    const editorStore = useEditorStore();
    vi.spyOn(editorStore, "fetchVersions").mockResolvedValue([
      { id: 2, status: "draft", content_html: "<p>current draft</p>" },
    ]);
    const updateSpy = vi.spyOn(editorStore, "updateDraft").mockResolvedValue({});

    const wrapper = mount(EditPageModal, { props: { page: { id: 7, title: "Test Page", status: "draft" } } });
    await flushPromises();
    await wrapper.find('[data-testid="edit-page-save-draft"]').trigger("click");
    await flushPromises();

    expect(updateSpy).toHaveBeenCalledWith(7, expect.any(String));
    expect(wrapper.emitted("updated")).toBeTruthy();
    expect(wrapper.emitted("close")).toBeTruthy();
  });

  it("emits close when Cancel is clicked", async () => {
    const editorStore = useEditorStore();
    vi.spyOn(editorStore, "fetchVersions").mockResolvedValue([
      { id: 2, status: "draft", content_html: "<p>current draft</p>" },
    ]);

    const wrapper = mount(EditPageModal, { props: { page: { id: 7, title: "Test Page", status: "draft" } } });
    await flushPromises();
    await wrapper.find('[data-testid="edit-page-cancel"]').trigger("click");
    expect(wrapper.emitted("close")).toBeTruthy();
  });
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd frontend && npm test -- EditPageModal.test.ts`
Expected: FAIL — component file doesn't exist.

- [ ] **Step 3: Implement**

Create `frontend/src/components/EditPageModal.vue`:

```vue
<script setup lang="ts">
import { ref, onMounted } from "vue";
import RichTextEditor from "./RichTextEditor.vue";
import { useEditorStore } from "../stores/editor";

const props = defineProps<{ page: { id: number; title: string; status: string } }>();
const emit = defineEmits<{ (e: "close"): void; (e: "updated"): void }>();

const editorStore = useEditorStore();
const content = ref("");
const loading = ref(true);
const error = ref("");

const ACTIVE_DRAFT_STATUSES = ["draft", "pending_review", "rejected"];

onMounted(async () => {
  try {
    const versions = await editorStore.fetchVersions(props.page.id);
    const activeDraft = versions.find((v: any) => ACTIVE_DRAFT_STATUSES.includes(v.status));
    if (activeDraft) {
      content.value = activeDraft.content_html;
    } else {
      const newDraft = await editorStore.createDraftFromPublished(props.page.id);
      content.value = newDraft.content_html;
    }
  } catch (err) {
    error.value = "Failed to load page content.";
  } finally {
    loading.value = false;
  }
});

async function handleSaveDraft() {
  error.value = "";
  try {
    await editorStore.updateDraft(props.page.id, content.value);
    emit("updated");
    emit("close");
  } catch (err) {
    error.value = "Failed to save draft.";
  }
}

async function handleSubmitForReview() {
  error.value = "";
  try {
    await editorStore.updateDraft(props.page.id, content.value);
    await editorStore.submitForReview(props.page.id);
    emit("updated");
    emit("close");
  } catch (err) {
    error.value = "Failed to submit for review.";
  }
}
</script>

<template>
  <div class="fixed inset-0 bg-black/40 flex items-center justify-center z-50">
    <div class="bg-white rounded-lg p-6 max-w-2xl w-full max-h-[90vh] overflow-auto flex flex-col gap-4">
      <h2 class="text-xl font-bold">Edit: {{ page.title }}</h2>
      <p v-if="loading">Loading...</p>
      <template v-else>
        <RichTextEditor v-model="content" />
        <p v-if="error" class="text-red-700">{{ error }}</p>
        <div class="flex gap-2 justify-end">
          <button type="button" data-testid="edit-page-cancel" class="bg-gray-200 rounded px-4 py-2" @click="emit('close')">
            Cancel
          </button>
          <button type="button" data-testid="edit-page-save-draft" class="bg-gray-200 rounded px-4 py-2" @click="handleSaveDraft">
            Save Draft
          </button>
          <button
            type="button"
            data-testid="edit-page-submit-review"
            class="bg-blue-600 text-white rounded px-4 py-2"
            @click="handleSubmitForReview"
          >
            Submit for Review
          </button>
        </div>
      </template>
    </div>
  </div>
</template>
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd frontend && npm test -- EditPageModal.test.ts`
Expected: PASS (4 passed).

- [ ] **Step 5: Commit**

```bash
git add frontend/src/components/EditPageModal.vue frontend/src/components/__tests__/EditPageModal.test.ts
git commit -m "feat: add EditPageModal component"
```

---

## Task 9: Wire it all into `AdminPagesView.vue`

**Files:**
- Modify: `frontend/src/views/AdminPagesView.vue`
- Test: `frontend/src/views/__tests__/AdminPagesView.test.ts` (new file/directory)

**Interfaces:**
- Consumes: `usePagesStore().allPages`/`.fetchAllPages()` (Task 4), `AddPageModal` (Task 7), `EditPageModal` (Task 8).
- Produces: renders `button[data-testid="admin-pages-add"]`, one `div[data-testid="admin-page-row-<id>"]` per page with an `button[data-testid="admin-page-edit-<id>"]`, and a `span[data-testid="admin-page-status-<id>"]` status badge.

- [ ] **Step 1: Write the failing test**

Create `frontend/src/views/__tests__/AdminPagesView.test.ts`:

```typescript
import { describe, it, expect, vi, beforeEach } from "vitest";
import { mount, flushPromises } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import AdminPagesView from "../AdminPagesView.vue";
import { useAdminStore } from "../../stores/admin";
import { usePagesStore } from "../../stores/pages";

describe("AdminPagesView", () => {
  beforeEach(() => setActivePinia(createPinia()));

  it("fetches page metrics and all pages, and renders the page list with an Add Page button", async () => {
    const adminStore = useAdminStore();
    vi.spyOn(adminStore, "fetchPageMetrics").mockResolvedValue(undefined as any);
    const pagesStore = usePagesStore();
    vi.spyOn(pagesStore, "fetchAllPages").mockImplementation(async () => {
      pagesStore.allPages = [
        { id: 1, slug: "intro", title: "Intro", parent_id: null, status: "published" },
        { id: 2, slug: "intro-child", title: "Intro Child", parent_id: 1, status: "draft" },
      ];
    });

    const wrapper = mount(AdminPagesView);
    await flushPromises();

    expect(wrapper.find('[data-testid="admin-pages-add"]').exists()).toBe(true);
    expect(wrapper.find('[data-testid="admin-page-row-1"]').exists()).toBe(true);
    expect(wrapper.find('[data-testid="admin-page-status-2"]').text()).toBe("draft");
  });

  it("opens the Add Page modal when the Add Page button is clicked", async () => {
    const adminStore = useAdminStore();
    vi.spyOn(adminStore, "fetchPageMetrics").mockResolvedValue(undefined as any);
    const pagesStore = usePagesStore();
    vi.spyOn(pagesStore, "fetchAllPages").mockResolvedValue(undefined as any);

    const wrapper = mount(AdminPagesView);
    await flushPromises();
    await wrapper.find('[data-testid="admin-pages-add"]').trigger("click");

    expect(wrapper.findComponent({ name: "AddPageModal" }).exists()).toBe(true);
  });

  it("opens the Edit Page modal for a specific row when its Edit button is clicked", async () => {
    const adminStore = useAdminStore();
    vi.spyOn(adminStore, "fetchPageMetrics").mockResolvedValue(undefined as any);
    const pagesStore = usePagesStore();
    vi.spyOn(pagesStore, "fetchAllPages").mockImplementation(async () => {
      pagesStore.allPages = [{ id: 1, slug: "intro", title: "Intro", parent_id: null, status: "published" }];
    });

    const wrapper = mount(AdminPagesView);
    await flushPromises();
    await wrapper.find('[data-testid="admin-page-edit-1"]').trigger("click");

    expect(wrapper.findComponent({ name: "EditPageModal" }).exists()).toBe(true);
  });
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd frontend && npm test -- AdminPagesView.test.ts`
Expected: FAIL — no Add Page button, no page rows, no modal components rendered.

- [ ] **Step 3: Implement**

`AddPageModal.vue` and `EditPageModal.vue` need `name` options for `findComponent({ name: ... })` to match — add `defineOptions({ name: "AddPageModal" })` / `defineOptions({ name: "EditPageModal" })` as the first line inside each `<script setup>` block (Tasks 7 and 8). Go back and add these now:

In `frontend/src/components/AddPageModal.vue`, right after `<script setup lang="ts">`:
```typescript
defineOptions({ name: "AddPageModal" });
```

In `frontend/src/components/EditPageModal.vue`, right after `<script setup lang="ts">`:
```typescript
defineOptions({ name: "EditPageModal" });
```

Replace `frontend/src/views/AdminPagesView.vue` in full:

```vue
<script setup lang="ts">
import { onMounted, ref, computed } from "vue";
import { useAdminStore } from "../stores/admin";
import { usePagesStore } from "../stores/pages";
import AddPageModal from "../components/AddPageModal.vue";
import EditPageModal from "../components/EditPageModal.vue";

const adminStore = useAdminStore();
const pagesStore = usePagesStore();

const showAddModal = ref(false);
const editingPage = ref<{ id: number; title: string; status: string } | null>(null);

onMounted(() => {
  adminStore.fetchPageMetrics();
  pagesStore.fetchAllPages();
});

interface PageRow {
  id: number;
  slug: string;
  title: string;
  parent_id?: number | null;
  status?: string;
  depth: number;
}

const pageRows = computed<PageRow[]>(() => {
  const byId = new Map(pagesStore.allPages.map((p) => [p.id, p]));
  function depthOf(page: (typeof pagesStore.allPages)[number]): number {
    let depth = 0;
    let current = page;
    const seen = new Set<number>();
    while (current.parent_id != null && !seen.has(current.id)) {
      seen.add(current.id);
      const parent = byId.get(current.parent_id);
      if (!parent) break;
      current = parent;
      depth += 1;
    }
    return depth;
  }
  return pagesStore.allPages
    .map((page) => ({ ...page, depth: depthOf(page) }))
    .sort((a, b) => a.depth - b.depth);
});

function openEdit(page: PageRow) {
  editingPage.value = { id: page.id, title: page.title, status: page.status ?? "no_content" };
}

function onPageChanged() {
  pagesStore.fetchAllPages();
}
</script>

<template>
  <main class="p-8 max-w-4xl mx-auto flex flex-col gap-8">
    <section>
      <div class="flex justify-between items-center mb-4">
        <h1 class="text-2xl font-bold">Pages</h1>
        <button
          type="button"
          data-testid="admin-pages-add"
          class="bg-blue-600 text-white rounded px-4 py-2"
          @click="showAddModal = true"
        >
          Add Page
        </button>
      </div>
      <div class="border rounded divide-y">
        <div
          v-for="row in pageRows"
          :key="row.id"
          :data-testid="`admin-page-row-${row.id}`"
          class="flex justify-between items-center px-4 py-2"
        >
          <span>{{ "— ".repeat(row.depth) }}{{ row.title }}</span>
          <div class="flex items-center gap-3">
            <span :data-testid="`admin-page-status-${row.id}`" class="text-xs uppercase text-gray-500">{{ row.status }}</span>
            <button
              type="button"
              :data-testid="`admin-page-edit-${row.id}`"
              class="text-blue-600 text-sm"
              @click="openEdit(row)"
            >
              Edit
            </button>
          </div>
        </div>
      </div>
    </section>

    <section>
      <h2 class="text-2xl font-bold mb-4">Page Metrics</h2>
      <table class="w-full text-left border-collapse">
        <thead>
          <tr class="border-b">
            <th class="py-2">Page</th>
            <th>Views</th>
            <th>Avg Rating</th>
            <th>Rating Count</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="metric in adminStore.pageMetrics" :key="metric.slug" class="border-b">
            <td class="py-2">{{ metric.title }}</td>
            <td>{{ metric.view_count }}</td>
            <td>{{ metric.average_rating?.toFixed(1) ?? "-" }}</td>
            <td>{{ metric.rating_count }}</td>
          </tr>
        </tbody>
      </table>
    </section>

    <AddPageModal
      v-if="showAddModal"
      :pages="pagesStore.allPages"
      @close="showAddModal = false"
      @created="onPageChanged"
    />
    <EditPageModal
      v-if="editingPage"
      :page="editingPage"
      @close="editingPage = null"
      @updated="onPageChanged"
    />
  </main>
</template>
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd frontend && npm test -- AdminPagesView.test.ts`
Expected: PASS (3 passed).

Then run the full frontend suite to check for regressions:

Run: `cd frontend && npm test`
Expected: all PASS.

- [ ] **Step 5: Commit**

```bash
git add frontend/src/views/AdminPagesView.vue frontend/src/views/__tests__/AdminPagesView.test.ts frontend/src/components/AddPageModal.vue frontend/src/components/EditPageModal.vue
git commit -m "feat: wire Add Page and Edit Page into AdminPagesView"
```

---

## Task 10: Full-suite verification and manual smoke test

**Files:** none (verification only)

**Interfaces:** none.

- [ ] **Step 1: Run the full backend test suite**

Run: `cd backend && poetry run pytest`
Expected: all tests pass, no regressions in `test_pages_api.py`, `test_version_history_api.py`, `test_rollback_api.py`, `test_review_api.py`.

- [ ] **Step 2: Run the full frontend test suite**

Run: `cd frontend && npm test`
Expected: all tests pass.

- [ ] **Step 3: Manual smoke test**

Start both servers:
```bash
cd backend && poetry run uvicorn app.main:app --reload
```
```bash
cd frontend && npm run dev
```

In the browser, log in as the seeded admin user, navigate to `/admin/pages`, and verify:
1. The page list renders with existing pages and status badges.
2. Clicking "Add Page" opens the modal; typing a title auto-fills the slug; searching the parent combobox filters correctly; selecting a parent and clicking "Save Draft" creates the page and the list refreshes to show it.
3. Clicking "Edit" on a draft-status page loads its content into the editor; editing and "Save Draft" persists the change (reload the page and re-open Edit to confirm).
4. Clicking "Edit" on a published-status page successfully branches a new draft (status badge changes to "draft" after edit) without erroring.

- [ ] **Step 4: Report results**

No commit for this task — it's a verification checkpoint. If any step fails, open a new task to fix the regression before considering the plan complete.

---

## Self-Review Notes

- **Spec coverage:** `/pages/all` → Task 1. Author-check relaxation (update_draft/submit_for_review/list_versions) → Task 2. `new-draft` endpoint → Task 3. `allPages`/`fetchAllPages` → Task 4. `parent_id`/`fetchVersions`/`createDraftFromPublished` → Task 5. `ParentPageCombobox` → Task 6. `AddPageModal` → Task 7. `EditPageModal` → Task 8. `AdminPagesView` wiring → Task 9. Manual verification → Task 10. All spec sections covered.
- **Placeholder scan:** no TBD/TODO; all steps have concrete code.
- **Type consistency:** `PageSummary.status?: string` (Task 4) matches usage in `AdminPagesView` (Task 9) and `EditPageModal`'s expectations of version status strings (Task 8). `CreatePagePayload.parent_id` (Task 5) matches `AddPageModal`'s `createPage` call (Task 7). `fetchVersions`/`createDraftFromPublished` names match between Task 5 (store) and Tasks 8/9 (consumers).
