# Review Queue List + Split-Pane Detail Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the single-page "every pending submission fully expanded" ReviewView with a list of pages awaiting review (title, submitter, submitted date) whose "Action" link opens a dedicated split-pane detail page (HTML editor + live rendered preview) for that one submission.

**Architecture:** Backend adds a `submitted_at` timestamp to `PageVersion`, enriches the existing queue endpoint with page/author info, and adds a single-version detail endpoint. Frontend splits the current `ReviewView` into a list view and a new routed detail view, with the review store gaining one new fetch action.

**Tech Stack:** FastAPI + SQLModel + pytest (backend), Vue 3 `<script setup>` + Pinia + Vue Router + Vitest + `@vue/test-utils` (frontend). No new dependencies.

## Global Constraints

- Dependency management is Poetry only (backend); no bare pip/venv. Run backend commands from `backend/`.
- Backend tests require a real PostgreSQL database via `DATABASE_URL` in `backend/.env` — no mocks/sqlite. Run via `poetry run pytest`.
- No Alembic — schema changes picked up by `create_all()` on next `init_db()`.
- Frontend tests run via `npm test` (vitest) from `frontend/`.
- The live preview pane renders the reviewer's own in-progress edits via `v-html`, not persisted/served content — no extra sanitization step needed there (per spec).
- The three review actions (Reject / Edit+Reject / Edit+Publish) and their business logic are unchanged — only navigation/presentation changes.
- Full spec: `docs/superpowers/specs/2026-07-05-review-queue-list-design.md`.

---

## Task 1: `PageVersion.submitted_at` + set on submit

**Files:**
- Modify: `backend/app/models/page.py` (add field to `PageVersion`)
- Modify: `backend/app/api/pages.py` (add datetime import, set field in `submit_for_review`)
- Test: `backend/tests/test_pages_api.py`

**Interfaces:**
- Produces: `PageVersion.submitted_at: datetime | None`, set to the current UTC time whenever a draft transitions to `"pending_review"` via `POST /pages/{page_id}/submit`.

- [ ] **Step 1: Write the failing test**

Append to `backend/tests/test_pages_api.py`:

```python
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd backend && poetry run pytest tests/test_pages_api.py -k "submitted_at" -v`
Expected: FAIL — `KeyError: 'submitted_at'` or the field is `None`/absent (model doesn't have it yet).

- [ ] **Step 3: Implement**

In `backend/app/models/page.py`, add to the `PageVersion` class (alongside `reviewed_at`):

```python
    submitted_at: datetime | None = Field(default=None)
```

In `backend/app/api/pages.py`, add the import at the top (after the existing `from fastapi import ...` line):

```python
from datetime import datetime, timezone
```

Then in `submit_for_review`, before `session.add(draft)`:

```python
    draft.status = "pending_review"
    draft.submitted_at = datetime.now(timezone.utc)
    session.add(draft)
```

(This replaces the existing single-line `draft.status = "pending_review"` immediately followed by `session.add(draft)` — insert the new line between them.)

- [ ] **Step 4: Run test to verify it passes**

Run: `cd backend && poetry run pytest tests/test_pages_api.py -v`
Expected: all PASS, including the new test and all pre-existing ones (no regressions).

- [ ] **Step 5: Commit**

```bash
git add backend/app/models/page.py backend/app/api/pages.py backend/tests/test_pages_api.py
git commit -m "feat: track submitted_at when a draft is submitted for review"
```

---

## Task 2: Enrich `GET /review/queue` + add `GET /review/{version_id}`

**Files:**
- Modify: `backend/app/api/review.py`
- Test: `backend/tests/test_review_api.py`

**Interfaces:**
- Produces: `GET /review/queue` → `{"queue": [{"id", "page_id", "page_title", "page_slug", "content_html", "author_email", "submitted_at", "status"}]}`.
- Produces: `GET /review/{version_id}` → `{"version": {"id", "page_id", "page_title", "page_slug", "content_html", "author_email", "submitted_at", "status"}}`. 404 if not found/not pending_review, 403 if the reviewer is the author. Role-gated to `reviewer`/`admin` (same as existing action endpoints).
- Consumes: `_get_reviewable_version(session, version_id, reviewer)` (already defined in this file).

- [ ] **Step 1: Write the failing tests**

Append to `backend/tests/test_review_api.py`:

```python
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
    body = response.json()["version"]
    assert body["page_title"] == page.title
    assert body["author_email"] == "author5@example.com"
    app.dependency_overrides.clear()


def test_get_review_detail_403_for_own_submission(session):
    author = _user_with_role(session, "author6@example.com", "reviewer")
    _, version = _pending_page(session, author)
    client = _client(session)

    response = client.get(f"/review/{version.id}", headers=_auth(author))
    assert response.status_code == 403
    app.dependency_overrides.clear()


def test_get_review_detail_404_for_non_pending_version(session):
    author = _user_with_role(session, "author7@example.com", "editor")
    reviewer = _user_with_role(session, "reviewer7@example.com", "reviewer")
    page, version = _pending_page(session, author)
    version.status = "published"
    session.add(version)
    session.commit()
    client = _client(session)

    response = client.get(f"/review/{version.id}", headers=_auth(reviewer))
    assert response.status_code == 404
    app.dependency_overrides.clear()
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd backend && poetry run pytest tests/test_review_api.py -k "review_queue_includes or review_detail" -v`
Expected: FAIL — `queue`/`version` items lack `page_title`/`page_slug`/`author_email` keys, and `GET /review/{version_id}` doesn't exist (404 route not found, not the intended 404 body).

- [ ] **Step 3: Implement**

Replace `backend/app/api/review.py` in full:

```python
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select
from app.db import get_session
from app.core.deps import get_current_user, require_roles
from app.models.user import User
from app.models.page import Page, PageVersion
from app.schemas.review import RejectRequest, EditRejectRequest, EditPublishRequest
from app.services.sanitize import sanitize_html

router = APIRouter(prefix="/review", tags=["review"])


def _enrich(session: Session, version: PageVersion) -> dict:
    page = session.get(Page, version.page_id)
    author = session.get(User, version.author_id)
    return {
        "id": version.id,
        "page_id": version.page_id,
        "page_title": page.title if page else None,
        "page_slug": page.slug if page else None,
        "content_html": version.content_html,
        "author_email": author.email if author else None,
        "submitted_at": version.submitted_at,
        "status": version.status,
    }


@router.get("/queue")
def review_queue(
    session: Session = Depends(get_session),
    reviewer: User = Depends(get_current_user),
    _: None = Depends(require_roles("reviewer", "admin")),
):
    versions = session.exec(
        select(PageVersion)
        .where(PageVersion.status == "pending_review")
        .where(PageVersion.author_id != reviewer.id)
    ).all()
    return {"queue": [_enrich(session, v) for v in versions]}


def _get_reviewable_version(session: Session, version_id: int, reviewer: User) -> PageVersion:
    version = session.get(PageVersion, version_id)
    if not version or version.status != "pending_review":
        raise HTTPException(status_code=404, detail="No pending version found")
    if version.author_id == reviewer.id:
        raise HTTPException(status_code=403, detail="Cannot review your own submission")
    return version


@router.get("/{version_id}")
def get_review_detail(
    version_id: int,
    session: Session = Depends(get_session),
    reviewer: User = Depends(get_current_user),
    _: None = Depends(require_roles("reviewer", "admin")),
):
    version = _get_reviewable_version(session, version_id, reviewer)
    return {"version": _enrich(session, version)}


@router.post("/{version_id}/reject")
def reject(
    version_id: int,
    payload: RejectRequest,
    session: Session = Depends(get_session),
    reviewer: User = Depends(get_current_user),
    _: None = Depends(require_roles("reviewer", "admin")),
):
    version = _get_reviewable_version(session, version_id, reviewer)
    version.status = "rejected"
    version.reviewer_id = reviewer.id
    version.reviewer_comment = payload.comment
    version.reviewed_at = datetime.now(timezone.utc)
    session.add(version)
    session.commit()
    session.refresh(version)
    return {"version": version}


@router.post("/{version_id}/edit-reject")
def edit_reject(
    version_id: int,
    payload: EditRejectRequest,
    session: Session = Depends(get_session),
    reviewer: User = Depends(get_current_user),
    _: None = Depends(require_roles("reviewer", "admin")),
):
    version = _get_reviewable_version(session, version_id, reviewer)
    version.content_html = sanitize_html(payload.content_html)
    version.status = "rejected"
    version.reviewer_id = reviewer.id
    version.reviewer_comment = payload.comment
    version.reviewed_at = datetime.now(timezone.utc)
    session.add(version)
    session.commit()
    session.refresh(version)
    return {"version": version}


def _promote_to_published(session: Session, version: PageVersion) -> None:
    prior_published = session.exec(
        select(PageVersion)
        .where(PageVersion.page_id == version.page_id)
        .where(PageVersion.status == "published")
    ).first()
    if prior_published:
        prior_published.status = "superseded"
        session.add(prior_published)
    version.status = "published"


@router.post("/{version_id}/edit-publish")
def edit_publish(
    version_id: int,
    payload: EditPublishRequest,
    session: Session = Depends(get_session),
    reviewer: User = Depends(get_current_user),
    _: None = Depends(require_roles("reviewer", "admin")),
):
    version = _get_reviewable_version(session, version_id, reviewer)
    if payload.content_html is not None:
        version.content_html = sanitize_html(payload.content_html)
    version.reviewer_id = reviewer.id
    version.reviewed_at = datetime.now(timezone.utc)
    _promote_to_published(session, version)
    session.add(version)
    session.commit()
    session.refresh(version)
    return {"version": version}
```

Note: `/review/{version_id}` (the new GET route) must be declared before none of the existing `/review/{version_id}/reject` etc. routes conflict — FastAPI matches by full path including the trailing segment, so `GET /review/5` and `POST /review/5/reject` don't collide. No route-ordering concern here (unlike `/pages/{slug}` vs `/pages/all` in the pages router).

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd backend && poetry run pytest tests/test_review_api.py -v`
Expected: all PASS, including all 4 new tests and every pre-existing test in the file (no regressions to reject/edit-reject/edit-publish).

- [ ] **Step 5: Commit**

```bash
git add backend/app/api/review.py backend/tests/test_review_api.py
git commit -m "feat: enrich review queue and add GET /review/{id} detail endpoint"
```

---

## Task 3: `review` store — enriched type + `fetchVersion`

**Files:**
- Modify: `frontend/src/stores/review.ts`
- Test: `frontend/src/stores/__tests__/review.test.ts`

**Interfaces:**
- Produces: `PendingVersion` extended with `page_title: string`, `page_slug: string`, `author_email: string`, `submitted_at: string`, `status: string`. `useReviewStore().fetchVersion(versionId: number): Promise<PendingVersion>` — calls `GET /review/{versionId}`, returns `response.data.version` (does not mutate `queue`).
- Consumes: nothing new — same `apiClient` as before.

- [ ] **Step 1: Write the failing test**

Add to `frontend/src/stores/__tests__/review.test.ts` (inside the existing `describe("review store", ...)` block):

```typescript
  it("fetchVersion returns the single enriched version without touching queue", async () => {
    (apiClient.get as any).mockResolvedValueOnce({
      data: {
        version: {
          id: 1,
          page_id: 2,
          page_title: "Getting Started",
          page_slug: "getting-started",
          content_html: "<p>x</p>",
          author_email: "author@example.com",
          submitted_at: "2026-07-05T09:30:00Z",
          status: "pending_review",
        },
      },
    });
    const store = useReviewStore();
    const version = await store.fetchVersion(1);
    expect(apiClient.get).toHaveBeenCalledWith("/review/1");
    expect(version.page_title).toBe("Getting Started");
    expect(store.queue).toHaveLength(0);
  });
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd frontend && npm test -- review.test.ts`
Expected: FAIL with `store.fetchVersion is not a function`.

- [ ] **Step 3: Implement**

Replace `frontend/src/stores/review.ts` in full:

```typescript
import { defineStore } from "pinia";
import { apiClient } from "../api/client";

export interface PendingVersion {
  id: number;
  content_html: string;
  page_id: number;
  page_title: string;
  page_slug: string;
  author_email: string;
  submitted_at: string;
  status: string;
}

export const useReviewStore = defineStore("review", {
  state: () => ({ queue: [] as PendingVersion[] }),
  actions: {
    async fetchQueue() {
      const response = await apiClient.get("/review/queue");
      this.queue = response.data.queue;
    },
    async fetchVersion(versionId: number): Promise<PendingVersion> {
      const response = await apiClient.get(`/review/${versionId}`);
      return response.data.version;
    },
    async reject(versionId: number, comment: string) {
      const response = await apiClient.post(`/review/${versionId}/reject`, { comment });
      return response.data;
    },
    async editReject(versionId: number, contentHtml: string, comment: string) {
      const response = await apiClient.post(`/review/${versionId}/edit-reject`, {
        content_html: contentHtml,
        comment,
      });
      return response.data;
    },
    async editPublish(versionId: number, contentHtml?: string) {
      const response = await apiClient.post(`/review/${versionId}/edit-publish`, {
        content_html: contentHtml,
      });
      return response.data;
    },
  },
});
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd frontend && npm test -- review.test.ts`
Expected: PASS (3 tests: the 2 pre-existing plus the new one).

- [ ] **Step 5: Commit**

```bash
git add frontend/src/stores/review.ts frontend/src/stores/__tests__/review.test.ts
git commit -m "feat: add fetchVersion and enriched PendingVersion to review store"
```

---

## Task 4: `ReviewView.vue` becomes a list

**Files:**
- Modify: `frontend/src/views/ReviewView.vue`
- Test: `frontend/src/views/__tests__/ReviewView.test.ts` (new file)

**Interfaces:**
- Consumes: `useReviewStore().queue` / `.fetchQueue()` (Task 3's enriched `PendingVersion`); `formatDateTime` from `../utils/dateFormat` (existing util).
- Produces: renders one `[data-testid="review-row-<id>"]` per queue item, each containing the page title, `author_email`, `formatDateTime(submitted_at)`, and a `router-link` `[data-testid="review-action-<id>"]` to `/review/${id}`.

- [ ] **Step 1: Write the failing test**

Create `frontend/src/views/__tests__/ReviewView.test.ts`:

```typescript
import { describe, it, expect, vi, beforeEach } from "vitest";
import { mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { createRouter, createMemoryHistory } from "vue-router";
import ReviewView from "../ReviewView.vue";
import { useReviewStore } from "../../stores/review";

function makeRouter() {
  return createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: "/review", name: "review", component: ReviewView },
      { path: "/review/:versionId", name: "review-detail", component: { template: "<div />" } },
    ],
  });
}

describe("ReviewView", () => {
  beforeEach(() => setActivePinia(createPinia()));

  it("renders one row per pending version with title, submitter, submitted date, and an Action link", async () => {
    const router = makeRouter();
    const reviewStore = useReviewStore();
    vi.spyOn(reviewStore, "fetchQueue").mockImplementation(async () => {
      reviewStore.queue = [
        {
          id: 5,
          page_id: 9,
          page_title: "Installation Guide",
          page_slug: "installation-guide",
          content_html: "<p>x</p>",
          author_email: "editor@example.com",
          submitted_at: "2026-07-05T09:30:00Z",
          status: "pending_review",
        },
      ];
    });

    await router.push("/review");
    await router.isReady();
    const wrapper = mount(ReviewView, { global: { plugins: [router] } });
    await wrapper.vm.$nextTick();

    const row = wrapper.find('[data-testid="review-row-5"]');
    expect(row.text()).toContain("Installation Guide");
    expect(row.text()).toContain("editor@example.com");
    expect(row.text()).toContain("05/07/2026");

    const action = wrapper.find('[data-testid="review-action-5"]');
    expect(action.attributes("href")).toBe("/review/5");
  });

  it("shows the empty state when there are no pending submissions", async () => {
    const router = makeRouter();
    const reviewStore = useReviewStore();
    vi.spyOn(reviewStore, "fetchQueue").mockResolvedValue(undefined as any);

    await router.push("/review");
    await router.isReady();
    const wrapper = mount(ReviewView, { global: { plugins: [router] } });
    await wrapper.vm.$nextTick();

    expect(wrapper.text()).toContain("No pending submissions.");
  });
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd frontend && npm test -- ReviewView.test.ts`
Expected: FAIL — no `[data-testid="review-row-5"]` etc. in the current fully-expanded-editor markup.

- [ ] **Step 3: Implement**

Replace `frontend/src/views/ReviewView.vue` in full:

```vue
<script setup lang="ts">
import { onMounted } from "vue";
import { useReviewStore } from "../stores/review";
import { formatDateTime } from "../utils/dateFormat";

const reviewStore = useReviewStore();

onMounted(() => reviewStore.fetchQueue());
</script>

<template>
  <main class="p-8 max-w-3xl mx-auto flex flex-col gap-4">
    <h1 class="text-2xl font-bold">Review Queue</h1>
    <div class="border rounded divide-y">
      <div
        v-for="version in reviewStore.queue"
        :key="version.id"
        :data-testid="`review-row-${version.id}`"
        class="flex justify-between items-center px-4 py-3"
      >
        <div>
          <p class="font-semibold">{{ version.page_title }}</p>
          <p class="text-sm text-gray-600">
            {{ version.author_email }} — {{ formatDateTime(version.submitted_at) }}
          </p>
        </div>
        <router-link
          :data-testid="`review-action-${version.id}`"
          :to="`/review/${version.id}`"
          class="text-blue-600 text-sm font-semibold"
        >
          Action
        </router-link>
      </div>
    </div>
    <p v-if="reviewStore.queue.length === 0" class="text-gray-600">No pending submissions.</p>
  </main>
</template>
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd frontend && npm test -- ReviewView.test.ts`
Expected: PASS (2 tests).

- [ ] **Step 5: Commit**

```bash
git add frontend/src/views/ReviewView.vue frontend/src/views/__tests__/ReviewView.test.ts
git commit -m "feat: turn ReviewView into a list of pending submissions"
```

---

## Task 5: `ReviewDetailView.vue` (split pane) + route

**Files:**
- Create: `frontend/src/views/ReviewDetailView.vue`
- Modify: `frontend/src/router/index.ts` (add route)
- Test: `frontend/src/views/__tests__/ReviewDetailView.test.ts` (new file)

**Interfaces:**
- Consumes: `useReviewStore().fetchVersion`/`.reject`/`.editReject`/`.editPublish` (Task 3); `RichTextEditor` (existing, `v-model` prop `modelValue`/emit `update:modelValue`); `useRoute`/`useRouter` from `vue-router`.
- Produces: renders `[data-testid="review-detail-editor"]` (the `RichTextEditor`'s wrapping element is fine — the editor itself is asserted via its own existing tests, this view just needs to bind `v-model`), `[data-testid="review-detail-preview"]` (a `div` with `v-html` bound to the same content ref), `[data-testid="review-detail-comment"]` (textarea), `[data-testid="review-detail-reject"]`, `[data-testid="review-detail-edit-reject"]`, `[data-testid="review-detail-edit-publish"]` buttons, and `[data-testid="review-detail-error"]` (shown when `fetchVersion` fails).

- [ ] **Step 1: Write the failing test**

Create `frontend/src/views/__tests__/ReviewDetailView.test.ts`:

```typescript
import { describe, it, expect, vi, beforeEach } from "vitest";
import { mount, flushPromises } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { createRouter, createMemoryHistory } from "vue-router";
import ReviewDetailView from "../ReviewDetailView.vue";
import { useReviewStore } from "../../stores/review";

function makeRouter() {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: "/review", name: "review", component: { template: "<div />" } },
      { path: "/review/:versionId", name: "review-detail", component: ReviewDetailView },
    ],
  });
  return router;
}

const sampleVersion = {
  id: 5,
  page_id: 9,
  page_title: "Installation Guide",
  page_slug: "installation-guide",
  content_html: "<p>original content</p>",
  author_email: "editor@example.com",
  submitted_at: "2026-07-05T09:30:00Z",
  status: "pending_review",
};

describe("ReviewDetailView", () => {
  beforeEach(() => setActivePinia(createPinia()));

  async function mountDetail() {
    const router = makeRouter();
    const reviewStore = useReviewStore();
    vi.spyOn(reviewStore, "fetchVersion").mockResolvedValue({ ...sampleVersion });

    await router.push("/review/5");
    await router.isReady();
    const wrapper = mount(ReviewDetailView, { global: { plugins: [router] } });
    await flushPromises();
    return { wrapper, reviewStore, router };
  }

  it("loads the version content into the editor and preview pane", async () => {
    const { wrapper } = await mountDetail();
    expect(wrapper.find('[data-testid="review-detail-preview"]').html()).toContain("original content");
  });

  it("updates the preview pane live as the editor content changes", async () => {
    const { wrapper } = await mountDetail();
    const editor = wrapper.findComponent({ name: "RichTextEditor" });
    await editor.vm.$emit("update:modelValue", "<p>edited content</p>");
    await wrapper.vm.$nextTick();

    expect(wrapper.find('[data-testid="review-detail-preview"]').html()).toContain("edited content");
  });

  it("calls reject with the version id and comment, then navigates back to /review", async () => {
    const { wrapper, reviewStore, router } = await mountDetail();
    const rejectSpy = vi.spyOn(reviewStore, "reject").mockResolvedValue({});
    const pushSpy = vi.spyOn(router, "push");

    await wrapper.find('[data-testid="review-detail-comment"]').setValue("needs work");
    await wrapper.find('[data-testid="review-detail-reject"]').trigger("click");
    await flushPromises();

    expect(rejectSpy).toHaveBeenCalledWith(5, "needs work");
    expect(pushSpy).toHaveBeenCalledWith("/review");
  });

  it("calls editPublish with the version id and current content, then navigates back to /review", async () => {
    const { wrapper, reviewStore, router } = await mountDetail();
    const publishSpy = vi.spyOn(reviewStore, "editPublish").mockResolvedValue({});
    const pushSpy = vi.spyOn(router, "push");

    const editor = wrapper.findComponent({ name: "RichTextEditor" });
    await editor.vm.$emit("update:modelValue", "<p>final content</p>");
    await wrapper.find('[data-testid="review-detail-edit-publish"]').trigger("click");
    await flushPromises();

    expect(publishSpy).toHaveBeenCalledWith(5, "<p>final content</p>");
    expect(pushSpy).toHaveBeenCalledWith("/review");
  });

  it("shows an error and does not render the panes when fetchVersion fails", async () => {
    const router = makeRouter();
    const reviewStore = useReviewStore();
    vi.spyOn(reviewStore, "fetchVersion").mockRejectedValue(new Error("not found"));

    await router.push("/review/5");
    await router.isReady();
    const wrapper = mount(ReviewDetailView, { global: { plugins: [router] } });
    await flushPromises();

    expect(wrapper.find('[data-testid="review-detail-error"]').exists()).toBe(true);
    expect(wrapper.find('[data-testid="review-detail-preview"]').exists()).toBe(false);
  });
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd frontend && npm test -- ReviewDetailView.test.ts`
Expected: FAIL — component file doesn't exist.

- [ ] **Step 3: Implement**

`RichTextEditor.vue` needs a `name` option for `findComponent({ name: "RichTextEditor" })` to match. Check `frontend/src/components/RichTextEditor.vue` first — if it has no `defineOptions({ name: ... })`, add one as the first line inside its `<script setup lang="ts">`:

```typescript
defineOptions({ name: "RichTextEditor" });
```

(If `RichTextEditor.vue` already exports a name via `<script>` block or component filename inference works with `findComponent({ name })` in this project's Vue Test Utils version, skip this — verify by running the test after adding `ReviewDetailView.vue` below; add the `defineOptions` line only if the "updates the preview pane live" test can't find the component.)

Create `frontend/src/views/ReviewDetailView.vue`:

```vue
<script setup lang="ts">
import { ref, onMounted } from "vue";
import { useRoute, useRouter } from "vue-router";
import RichTextEditor from "../components/RichTextEditor.vue";
import { useReviewStore } from "../stores/review";
import type { PendingVersion } from "../stores/review";

const route = useRoute();
const router = useRouter();
const reviewStore = useReviewStore();

const versionId = Number(route.params.versionId);
const version = ref<PendingVersion | null>(null);
const content = ref("");
const comment = ref("");
const loading = ref(true);
const error = ref("");

onMounted(async () => {
  try {
    version.value = await reviewStore.fetchVersion(versionId);
    content.value = version.value.content_html;
  } catch (err) {
    error.value = "Could not load this submission. It may have already been reviewed.";
  } finally {
    loading.value = false;
  }
});

async function handleReject() {
  await reviewStore.reject(versionId, comment.value);
  router.push("/review");
}

async function handleEditReject() {
  await reviewStore.editReject(versionId, content.value, comment.value);
  router.push("/review");
}

async function handleEditPublish() {
  await reviewStore.editPublish(versionId, content.value);
  router.push("/review");
}
</script>

<template>
  <main class="p-8 max-w-6xl mx-auto flex flex-col gap-4">
    <router-link to="/review" class="text-sm text-blue-600">← Back to queue</router-link>
    <p v-if="loading">Loading...</p>
    <p v-else-if="error" data-testid="review-detail-error" class="text-red-700">{{ error }}</p>
    <template v-else-if="version">
      <h1 class="text-2xl font-bold">{{ version.page_title }}</h1>
      <p class="text-sm text-gray-600">
        Submitted by {{ version.author_email }}
      </p>
      <div class="grid grid-cols-2 gap-4">
        <div data-testid="review-detail-editor">
          <RichTextEditor v-model="content" />
        </div>
        <div data-testid="review-detail-preview" class="prose max-w-none border rounded p-4" v-html="content"></div>
      </div>
      <textarea
        data-testid="review-detail-comment"
        v-model="comment"
        placeholder="Reviewer comment (required for reject)"
        class="border rounded px-3 py-2"
      ></textarea>
      <div class="flex gap-2">
        <button type="button" data-testid="review-detail-reject" class="bg-red-600 text-white rounded px-4 py-2" @click="handleReject">
          Reject
        </button>
        <button
          type="button"
          data-testid="review-detail-edit-reject"
          class="bg-orange-600 text-white rounded px-4 py-2"
          @click="handleEditReject"
        >
          Edit + Reject
        </button>
        <button
          type="button"
          data-testid="review-detail-edit-publish"
          class="bg-green-600 text-white rounded px-4 py-2"
          @click="handleEditPublish"
        >
          Edit + Publish
        </button>
      </div>
    </template>
  </main>
</template>
```

In `frontend/src/router/index.ts`, add the new route immediately after the existing `/review` route (after its closing `},`):

```typescript
    {
      path: "/review/:versionId",
      name: "review-detail",
      component: () => import("../views/ReviewDetailView.vue"),
      meta: { requiresRole: "reviewer" },
    },
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd frontend && npm test -- ReviewDetailView.test.ts`
Expected: PASS (5 tests). If the "updates the preview pane live" test fails specifically with `findComponent({ name: "RichTextEditor" })` returning an empty wrapper, add the `defineOptions({ name: "RichTextEditor" })` line described in Step 3 to `frontend/src/components/RichTextEditor.vue` and re-run.

- [ ] **Step 5: Commit**

```bash
git add frontend/src/views/ReviewDetailView.vue frontend/src/router/index.ts frontend/src/views/__tests__/ReviewDetailView.test.ts frontend/src/components/RichTextEditor.vue
git commit -m "feat: add ReviewDetailView split-pane editor/preview and its route"
```

---

## Task 6: Full-suite verification and manual smoke test

**Files:** none (verification only)

**Interfaces:** none.

- [ ] **Step 1: Run the full backend test suite**

Run: `cd backend && poetry run pytest`
Expected: all tests pass, no regressions in `test_pages_api.py`, `test_review_api.py`, or any other file.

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

In the browser:
1. As an editor, create a page and submit it for review (via `/admin/pages` if admin, or the editor flow).
2. Log in as a reviewer (a user with the `reviewer` role but not the author) and navigate to `/review`. Verify the list shows the page title, the author's email, and a submitted date in `dd/MM/yyyy hh:mm AM/PM` format.
3. Click "Action" on that row. Verify it navigates to `/review/<id>` and shows the split pane: editor on the left with the original content, live-updating preview on the right.
4. Type an edit in the editor and confirm the preview pane updates immediately without a page reload.
5. Add a reviewer comment and click "Edit + Publish". Confirm it navigates back to `/review` and the item is no longer in the list (re-fetch the queue).
6. Repeat with a second submission, this time clicking "Reject" (with a comment) — confirm it navigates back and the item disappears from the queue.

- [ ] **Step 4: Report results**

No commit for this task — it's a verification checkpoint. If any step fails, open a new task to fix the regression before considering the plan complete.

---

## Self-Review Notes

- **Spec coverage:** `submitted_at` field + set-on-submit → Task 1. Enriched `/review/queue` + new `GET /review/{id}` → Task 2. Store `fetchVersion`/enriched type → Task 3. `ReviewView` list → Task 4. `ReviewDetailView` split pane + route → Task 5. Manual verification → Task 6. All spec sections covered.
- **Placeholder scan:** no TBD/TODO; all steps have concrete code.
- **Type consistency:** `PendingVersion` fields (`page_title`, `page_slug`, `author_email`, `submitted_at`, `status`) defined in Task 3 match usage in Task 4 (`ReviewView`) and Task 5 (`ReviewDetailView`). `fetchVersion`/`reject`/`editReject`/`editPublish` signatures match between Task 3 (store) and Task 5 (consumer). Backend response shape (`_enrich` in Task 2) matches the frontend `PendingVersion` interface field names exactly (`page_title`, `page_slug`, `author_email`, `submitted_at`, `status`).
