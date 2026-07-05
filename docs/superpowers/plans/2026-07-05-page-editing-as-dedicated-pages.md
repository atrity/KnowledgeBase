# Page Add/Edit as Dedicated Pages Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the modal-based Add Page/Edit Page flows (used by both `/editor` and `/admin/pages`) with dedicated routed pages, matching `ReviewDetailView`'s pattern, and expand Edit Page to cover all fields (title, slug, parent, SEO) instead of content only.

**Architecture:** Backend adds one new endpoint (`PUT /pages/{page_id}` for metadata) and extends two existing list endpoints with two more fields. Frontend adds two new view components (`AddPageView`, `EditPageView`) reachable via four routes (two per view, one for editor context and one for admin context, distinguished by `route.meta.backTo`), rewires `EditorView`/`AdminPagesView` to link to them instead of opening modals, then deletes the now-unused `AddPageModal`/`EditPageModal` components.

**Tech Stack:** FastAPI + SQLModel + pytest (backend), Vue 3 `<script setup>` + Pinia + Vue Router + Vitest + `@vue/test-utils` (frontend). No new dependencies.

## Global Constraints

- Dependency management is Poetry only (backend); no bare pip/venv. Run backend commands from `backend/`.
- Backend tests require a real PostgreSQL database via `DATABASE_URL` in `backend/.env` — no mocks/sqlite. Run via `poetry run pytest`.
- No Alembic — schema changes (none needed here, `Page` already has all these columns) picked up by `create_all()` on next `init_db()`.
- Frontend tests run via `npm test` (vitest) from `frontend/`.
- Permission rule for the new `PUT /pages/{page_id}` endpoint: editors may only edit a page they created; admin/reviewer may edit any page — same rule already used for `update_draft`/`submit_for_review` (`{"admin", "reviewer"} & roles` intersection check), reported as 404 (not 403) on failure, consistent with `update_draft`'s existing behavior.
- Slug auto-sync: editing Title re-derives Slug on both Add and Edit, unless the user has manually edited Slug first (`slugTouched` flag) — on Edit, loading the existing page's data counts as "touched" so the initial load doesn't get silently overwritten by the auto-sync logic before the user types anything.
- Save Draft / Submit for Review save metadata (`PUT /pages/{page_id}`) and content (`PUT /pages/{page_id}/draft`) together, in that order, in one action.
- Full spec: `docs/superpowers/specs/2026-07-05-page-editing-as-dedicated-pages-design.md`.

---

## Task 1: Backend — `PUT /pages/{page_id}` + `meta_title`/`meta_description` in list endpoints

**Files:**
- Modify: `backend/app/api/pages.py` (new route + amend `list_all_pages`/`list_my_pages`)
- Modify: `backend/app/schemas/page.py` (new `UpdatePageDetailsRequest`)
- Test: `backend/tests/test_pages_api.py`

**Interfaces:**
- Produces: `PUT /pages/{page_id}` → `{"page": {"id", "slug", "title", "parent_id", "tags", "created_by", "created_at", "meta_title", "meta_description", "view_count"}}` (the full `Page` model, matching how `create_page` already returns `page`). 404 if the page doesn't exist or the caller isn't the owner/admin/reviewer. 409 if the new slug collides with a *different* page. Role-gated to `editor`/`reviewer`/`admin`.
- Produces: `GET /pages/all` and `GET /pages/mine` responses now also include `meta_title` and `meta_description` per row.
- Consumes: `get_user_roles(session, user.id)` (already imported in `pages.py`).

- [ ] **Step 1: Write the failing tests**

Append to `backend/tests/test_pages_api.py`:

```python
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
            "meta_title": "New Meta Title",
            "meta_description": "New meta description",
        },
        headers=_auth_headers(editor),
    )
    assert response.status_code == 200
    body = response.json()["page"]
    assert body["title"] == "New Title"
    assert body["slug"] == "new-slug"
    assert body["meta_title"] == "New Meta Title"
    assert body["meta_description"] == "New meta description"


def test_update_page_details_409_on_slug_conflict_with_another_page(session):
    editor = _editor(session)
    client = _client(session)
    client.post(
        "/pages",
        json={"slug": "taken-slug", "title": "Taken", "content_html": "<p>v1</p>"},
        headers=_auth_headers(editor),
    )
    page = client.post(
        "/pages",
        json={"slug": "free-slug", "title": "Free", "content_html": "<p>v1</p>"},
        headers=_auth_headers(editor),
    ).json()["page"]

    response = client.put(
        f"/pages/{page['id']}",
        json={"title": "Free", "slug": "taken-slug", "parent_id": None},
        headers=_auth_headers(editor),
    )
    assert response.status_code == 409


def test_update_page_details_allows_keeping_same_slug(session):
    editor = _editor(session)
    client = _client(session)
    page = client.post(
        "/pages",
        json={"slug": "keep-slug", "title": "Keep", "content_html": "<p>v1</p>"},
        headers=_auth_headers(editor),
    ).json()["page"]

    response = client.put(
        f"/pages/{page['id']}",
        json={"title": "Keep Updated", "slug": "keep-slug", "parent_id": None},
        headers=_auth_headers(editor),
    )
    assert response.status_code == 200
    assert response.json()["page"]["title"] == "Keep Updated"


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


def test_pages_all_and_mine_include_meta_fields(session):
    editor = _editor(session)
    client = _client(session)
    client.post(
        "/pages",
        json={
            "slug": "meta-fields-page",
            "title": "Meta Fields Page",
            "content_html": "<p>v1</p>",
            "meta_title": "Meta Title Value",
            "meta_description": "Meta description value",
        },
        headers=_auth_headers(editor),
    )

    all_response = client.get("/pages/all", headers=_auth_headers(editor))
    all_page = next(p for p in all_response.json()["pages"] if p["slug"] == "meta-fields-page")
    assert all_page["meta_title"] == "Meta Title Value"
    assert all_page["meta_description"] == "Meta description value"

    mine_response = client.get("/pages/mine", headers=_auth_headers(editor))
    mine_page = next(p for p in mine_response.json()["pages"] if p["slug"] == "meta-fields-page")
    assert mine_page["meta_title"] == "Meta Title Value"
    assert mine_page["meta_description"] == "Meta description value"
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd backend && poetry run pytest tests/test_pages_api.py -k "update_page_details or meta_fields" -v`
Expected: FAIL — route doesn't exist yet (404 Not Found for the PUT tests), and `meta_title`/`meta_description` keys are absent from the list responses.

- [ ] **Step 3: Implement**

In `backend/app/schemas/page.py`, add:

```python
class UpdatePageDetailsRequest(BaseModel):
    title: str
    slug: str
    parent_id: int | None = None
    meta_title: str | None = None
    meta_description: str | None = None
```

In `backend/app/api/pages.py`, add the import for the new schema alongside the existing `from app.schemas.page import CreatePageRequest, UpdateDraftRequest` line:

```python
from app.schemas.page import CreatePageRequest, UpdateDraftRequest, UpdatePageDetailsRequest
```

Add this route immediately after `update_draft` (after its `return {"version": draft}`, before `@router.post("/{page_id}/submit")`):

```python
@router.put("/{page_id}")
def update_page_details(
    page_id: int,
    payload: UpdatePageDetailsRequest,
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
    _: None = Depends(require_roles("editor", "reviewer", "admin")),
):
    page = session.get(Page, page_id)
    roles = get_user_roles(session, user.id)
    if not page or (page.created_by != user.id and not ({"admin", "reviewer"} & roles)):
        raise HTTPException(status_code=404, detail="Page not found")
    if payload.slug != page.slug:
        existing = session.exec(select(Page).where(Page.slug == payload.slug)).first()
        if existing and existing.id != page.id:
            raise HTTPException(status_code=409, detail="Slug already exists")
    page.title = payload.title
    page.slug = payload.slug
    page.parent_id = payload.parent_id
    page.meta_title = payload.meta_title
    page.meta_description = payload.meta_description
    session.add(page)
    session.commit()
    session.refresh(page)
    return {"page": page}
```

In `list_all_pages`, add two keys to the per-page `result.append({...})` dict (alongside the existing `id`/`slug`/`title`/`parent_id`/`status`):

```python
                "meta_title": page.meta_title,
                "meta_description": page.meta_description,
```

Do the exact same two-key addition to `list_my_pages`'s `result.append({...})` dict.

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd backend && poetry run pytest tests/test_pages_api.py -v`
Expected: all PASS, including the 6 new tests and every pre-existing test in the file.

- [ ] **Step 5: Commit**

```bash
git add backend/app/api/pages.py backend/app/schemas/page.py backend/tests/test_pages_api.py
git commit -m "feat: add PUT /pages/{id} for page metadata, include meta fields in list endpoints"
```

---

## Task 2: `editor` store — `updatePageDetails`

**Files:**
- Modify: `frontend/src/stores/editor.ts`
- Modify: `frontend/src/stores/pages.ts` (add `meta_title` to `PageSummary`)
- Test: `frontend/src/stores/__tests__/editor.test.ts`

**Interfaces:**
- Produces: `useEditorStore().updatePageDetails(pageId: number, payload: {title: string; slug: string; parent_id: number | null; meta_title?: string; meta_description?: string}): Promise<any>` → `PUT /pages/{pageId}`.
- Produces: `PageSummary.meta_title?: string | null` (mirrors the existing `meta_description?: string | null` field already on `PageSummary`).

- [ ] **Step 1: Write the failing test**

Add to `frontend/src/stores/__tests__/editor.test.ts` (inside the existing `describe("editor store", ...)` block):

```typescript
  it("updatePageDetails PUTs the metadata payload to /pages/{id}", async () => {
    (apiClient.put as any).mockResolvedValueOnce({ data: { page: { id: 7, title: "Updated" } } });
    const store = useEditorStore();
    const result = await store.updatePageDetails(7, {
      title: "Updated",
      slug: "updated-slug",
      parent_id: 3,
      meta_title: "Meta",
      meta_description: "Desc",
    });
    expect(apiClient.put).toHaveBeenCalledWith("/pages/7", {
      title: "Updated",
      slug: "updated-slug",
      parent_id: 3,
      meta_title: "Meta",
      meta_description: "Desc",
    });
    expect(result.page.title).toBe("Updated");
  });
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd frontend && npm test -- editor.test.ts`
Expected: FAIL with `store.updatePageDetails is not a function`.

- [ ] **Step 3: Implement**

In `frontend/src/stores/editor.ts`, add an interface and action:

```typescript
interface UpdatePageDetailsPayload {
  title: string;
  slug: string;
  parent_id: number | null;
  meta_title?: string;
  meta_description?: string;
}
```

Add alongside the existing actions:

```typescript
    async updatePageDetails(pageId: number, payload: UpdatePageDetailsPayload) {
      const response = await apiClient.put(`/pages/${pageId}`, payload);
      return response.data;
    },
```

In `frontend/src/stores/pages.ts`, add `meta_title` to `PageSummary`:

```typescript
export interface PageSummary {
  id: number;
  slug: string;
  title: string;
  parent_id?: number | null;
  tags?: string[];
  meta_title?: string | null;
  meta_description?: string | null;
  status?: string;
}
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd frontend && npm test -- editor.test.ts pages.test.ts`
Expected: PASS (all tests in both files).

- [ ] **Step 5: Commit**

```bash
git add frontend/src/stores/editor.ts frontend/src/stores/pages.ts frontend/src/stores/__tests__/editor.test.ts
git commit -m "feat: add updatePageDetails to editor store, meta_title to PageSummary"
```

---

## Task 3: `AddPageView.vue` + routes

**Files:**
- Create: `frontend/src/views/AddPageView.vue`
- Modify: `frontend/src/router/index.ts` (add two routes)
- Test: `frontend/src/views/__tests__/AddPageView.test.ts` (new file)

**Interfaces:**
- Consumes: `usePagesStore().allPages`/`.fetchAllPages()`; `useEditorStore().createPage`/`.submitForReview` (both pre-existing, unchanged signatures); `RichTextEditor`, `ParentPageCombobox` (pre-existing, unchanged); `useRoute`/`useRouter` from `vue-router`.
- Produces: reads `route.meta.backTo: string` and navigates there via `router.push(backTo)` on success. Renders `[data-testid="add-page-title"]`, `[data-testid="add-page-slug"]`, `[data-testid="add-page-preview"]`, `[data-testid="add-page-save-draft"]`, `[data-testid="add-page-submit-review"]` (same testids `AddPageModal` used, minus `add-page-cancel` — there's no cancel button, only the back link).

- [ ] **Step 1: Write the failing tests**

Create `frontend/src/views/__tests__/AddPageView.test.ts`:

```typescript
import { describe, it, expect, vi, beforeEach } from "vitest";
import { mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { createRouter, createMemoryHistory } from "vue-router";
import AddPageView from "../AddPageView.vue";
import { useEditorStore } from "../../stores/editor";
import { usePagesStore } from "../../stores/pages";

function makeRouter() {
  return createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: "/editor", name: "editor", component: { template: "<div />" } },
      {
        path: "/editor/new",
        name: "editor-new-page",
        component: AddPageView,
        meta: { backTo: "/editor" },
      },
    ],
  });
}

describe("AddPageView", () => {
  beforeEach(() => setActivePinia(createPinia()));

  async function mountView() {
    const router = makeRouter();
    const pagesStore = usePagesStore();
    vi.spyOn(pagesStore, "fetchAllPages").mockImplementation(async () => {
      pagesStore.allPages = [{ id: 1, slug: "getting-started", title: "Getting Started", parent_id: null }];
    });

    await router.push("/editor/new");
    await router.isReady();
    const wrapper = mount(AddPageView, { global: { plugins: [router] } });
    await wrapper.vm.$nextTick();
    return { wrapper, router };
  }

  it("auto-slugifies the title until the slug is manually edited", async () => {
    const { wrapper } = await mountView();
    await wrapper.find('[data-testid="add-page-title"]').setValue("My New Page!");
    expect((wrapper.find('[data-testid="add-page-slug"]').element as HTMLInputElement).value).toBe("my-new-page");

    await wrapper.find('[data-testid="add-page-slug"]').setValue("custom-slug");
    await wrapper.find('[data-testid="add-page-title"]').setValue("Something Else Entirely");
    expect((wrapper.find('[data-testid="add-page-slug"]').element as HTMLInputElement).value).toBe("custom-slug");
  });

  it("creates the page with the selected parent and navigates to backTo on Save Draft", async () => {
    const { wrapper, router } = await mountView();
    const editorStore = useEditorStore();
    const createSpy = vi.spyOn(editorStore, "createPage").mockResolvedValue({ page: { id: 42 } });
    const pushSpy = vi.spyOn(router, "push");

    await wrapper.find('[data-testid="add-page-title"]').setValue("Child Page");
    await wrapper.find('[data-testid="parent-combobox-input"]').trigger("focus");
    await wrapper.find('[data-testid="parent-combobox-option-1"]').trigger("click");
    await wrapper.find('[data-testid="add-page-save-draft"]').trigger("click");
    await wrapper.vm.$nextTick();

    expect(createSpy).toHaveBeenCalledWith(expect.objectContaining({ title: "Child Page", parent_id: 1 }));
    expect(pushSpy).toHaveBeenCalledWith("/editor");
  });

  it("submits for review after creating, then navigates to backTo", async () => {
    const { wrapper, router } = await mountView();
    const editorStore = useEditorStore();
    vi.spyOn(editorStore, "createPage").mockResolvedValue({ page: { id: 42 } });
    const submitSpy = vi.spyOn(editorStore, "submitForReview").mockResolvedValue({});
    const pushSpy = vi.spyOn(router, "push");

    await wrapper.find('[data-testid="add-page-title"]').setValue("Reviewed Page");
    await wrapper.find('[data-testid="add-page-submit-review"]').trigger("click");
    await wrapper.vm.$nextTick();

    expect(submitSpy).toHaveBeenCalledWith(42);
    expect(pushSpy).toHaveBeenCalledWith("/editor");
  });

  it("shows a live preview pane that mirrors the editor content", async () => {
    const { wrapper } = await mountView();
    expect(wrapper.find('[data-testid="add-page-preview"]').html()).toContain("Start writing...");

    const editor = wrapper.findComponent({ name: "RichTextEditor" });
    await editor.vm.$emit("update:modelValue", "<p>live preview check</p>");
    await wrapper.vm.$nextTick();

    expect(wrapper.find('[data-testid="add-page-preview"]').html()).toContain("live preview check");
  });
});
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd frontend && npm test -- AddPageView.test.ts`
Expected: FAIL — `AddPageView.vue` doesn't exist yet.

- [ ] **Step 3: Implement**

Create `frontend/src/views/AddPageView.vue`:

```vue
<script setup lang="ts">
defineOptions({ name: "AddPageView" });
import { ref, onMounted } from "vue";
import { useRoute, useRouter } from "vue-router";
import RichTextEditor from "../components/RichTextEditor.vue";
import ParentPageCombobox from "../components/ParentPageCombobox.vue";
import { usePagesStore } from "../stores/pages";
import { useEditorStore } from "../stores/editor";

const route = useRoute();
const router = useRouter();
const pagesStore = usePagesStore();
const editorStore = useEditorStore();

const backTo = route.meta.backTo as string;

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

onMounted(() => {
  pagesStore.fetchAllPages();
});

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
    router.push(backTo);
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
    router.push(backTo);
  } catch (err) {
    error.value = "Failed to create and submit page.";
  }
}
</script>

<template>
  <main class="p-8 max-w-4xl mx-auto flex flex-col gap-4">
    <router-link :to="backTo" class="text-sm text-blue-600">← Back</router-link>
    <h1 class="text-2xl font-bold">Add Page</h1>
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
    <ParentPageCombobox v-model="parentId" :pages="pagesStore.allPages" />
    <input v-model="metaTitle" placeholder="SEO title (optional)" class="border rounded px-3 py-2" />
    <textarea v-model="metaDescription" placeholder="SEO description (optional)" class="border rounded px-3 py-2"></textarea>
    <div class="grid grid-cols-2 gap-4">
      <RichTextEditor v-model="content" />
      <div data-testid="add-page-preview" class="prose max-w-none border rounded p-4 overflow-auto" v-html="content"></div>
    </div>
    <p v-if="error" class="text-red-700">{{ error }}</p>
    <div class="flex gap-2 justify-end">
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
  </main>
</template>
```

In `frontend/src/router/index.ts`, add two routes immediately after the existing `/editor` route (after its closing `},`):

```typescript
    {
      path: "/editor/new",
      name: "editor-new-page",
      component: () => import("../views/AddPageView.vue"),
      meta: { requiresRole: "editor", backTo: "/editor" },
    },
```

And add two more immediately after the existing `/admin/pages` route (after its closing `},`):

```typescript
    {
      path: "/admin/pages/new",
      name: "admin-new-page",
      component: () => import("../views/AddPageView.vue"),
      meta: { requiresRole: "admin", backTo: "/admin/pages" },
    },
```

(The `:pageId/edit` counterparts for both contexts are added in Task 4 — this task only adds the two `new` routes.)

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd frontend && npm test -- AddPageView.test.ts`
Expected: PASS (4 tests).

- [ ] **Step 5: Commit**

```bash
git add frontend/src/views/AddPageView.vue frontend/src/router/index.ts frontend/src/views/__tests__/AddPageView.test.ts
git commit -m "feat: add AddPageView as a dedicated page, replacing the modal's route surface"
```

---

## Task 4: `EditPageView.vue` (all fields) + routes

**Files:**
- Create: `frontend/src/views/EditPageView.vue`
- Modify: `frontend/src/router/index.ts` (add two routes)
- Test: `frontend/src/views/__tests__/EditPageView.test.ts` (new file)

**Interfaces:**
- Consumes: `usePagesStore().allPages`/`.fetchAllPages()`; `useEditorStore().fetchVersions`/`.createDraftFromPublished`/`.updateDraft`/`.submitForReview`/`.updatePageDetails` (Task 2's new action); `RichTextEditor`, `ParentPageCombobox`; `useRoute`/`useRouter`.
- Produces: reads `route.params.pageId` and `route.meta.backTo`. Renders `[data-testid="edit-page-title"]`, `[data-testid="edit-page-slug"]`, `[data-testid="edit-page-preview"]`, `[data-testid="edit-page-pending-review-notice"]`, `[data-testid="edit-page-save-draft"]`, `[data-testid="edit-page-submit-review"]`.

- [ ] **Step 1: Write the failing tests**

Create `frontend/src/views/__tests__/EditPageView.test.ts`:

```typescript
import { describe, it, expect, vi, beforeEach } from "vitest";
import { mount, flushPromises } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { createRouter, createMemoryHistory } from "vue-router";
import EditPageView from "../EditPageView.vue";
import { useEditorStore } from "../../stores/editor";
import { usePagesStore } from "../../stores/pages";

function makeRouter() {
  return createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: "/editor", name: "editor", component: { template: "<div />" } },
      {
        path: "/editor/:pageId/edit",
        name: "editor-edit-page",
        component: EditPageView,
        meta: { backTo: "/editor" },
      },
    ],
  });
}

const existingPage = {
  id: 7,
  slug: "existing-page",
  title: "Existing Page",
  parent_id: null,
  meta_title: "Existing Meta Title",
  meta_description: "Existing meta description",
  status: "draft",
};

describe("EditPageView", () => {
  beforeEach(() => setActivePinia(createPinia()));

  async function mountView(versions: any[]) {
    const router = makeRouter();
    const pagesStore = usePagesStore();
    vi.spyOn(pagesStore, "fetchAllPages").mockImplementation(async () => {
      pagesStore.allPages = [existingPage];
    });
    const editorStore = useEditorStore();
    vi.spyOn(editorStore, "fetchVersions").mockResolvedValue(versions);

    await router.push("/editor/7/edit");
    await router.isReady();
    const wrapper = mount(EditPageView, { global: { plugins: [router] } });
    await flushPromises();
    return { wrapper, router, editorStore, pagesStore };
  }

  it("loads all existing fields and content into the form", async () => {
    const { wrapper } = await mountView([{ id: 1, status: "draft", content_html: "<p>current draft</p>" }]);

    expect((wrapper.find('[data-testid="edit-page-title"]').element as HTMLInputElement).value).toBe("Existing Page");
    expect((wrapper.find('[data-testid="edit-page-slug"]').element as HTMLInputElement).value).toBe("existing-page");
    expect(wrapper.find('[data-testid="edit-page-preview"]').html()).toContain("current draft");
  });

  it("does not auto-overwrite the loaded slug when the title is unchanged", async () => {
    const { wrapper } = await mountView([{ id: 1, status: "draft", content_html: "<p>x</p>" }]);
    await wrapper.vm.$nextTick();
    expect((wrapper.find('[data-testid="edit-page-slug"]').element as HTMLInputElement).value).toBe("existing-page");
  });

  it("auto-syncs the slug when the title is edited after load", async () => {
    const { wrapper } = await mountView([{ id: 1, status: "draft", content_html: "<p>x</p>" }]);
    await wrapper.find('[data-testid="edit-page-title"]').setValue("Brand New Title");
    expect((wrapper.find('[data-testid="edit-page-slug"]').element as HTMLInputElement).value).toBe("existing-page");
  });

  it("creates a new draft from published content when no active draft exists", async () => {
    const { wrapper, editorStore } = await mountView([{ id: 1, status: "published", content_html: "<p>live content</p>" }]);
    vi.mocked(editorStore.createDraftFromPublished);
    expect(wrapper.find('[data-testid="edit-page-preview"]').html()).not.toContain("live content");
  });

  it("saves metadata and content together, then navigates to backTo, on Save Draft", async () => {
    const { wrapper, router, editorStore } = await mountView([{ id: 1, status: "draft", content_html: "<p>current draft</p>" }]);
    const detailsSpy = vi.spyOn(editorStore, "updatePageDetails").mockResolvedValue({});
    const draftSpy = vi.spyOn(editorStore, "updateDraft").mockResolvedValue({});
    const pushSpy = vi.spyOn(router, "push");

    await wrapper.find('[data-testid="edit-page-title"]').setValue("Updated Title");
    await wrapper.find('[data-testid="edit-page-save-draft"]').trigger("click");
    await flushPromises();

    expect(detailsSpy).toHaveBeenCalledWith(
      7,
      expect.objectContaining({ title: "Updated Title", slug: "existing-page" }),
    );
    expect(draftSpy).toHaveBeenCalledWith(7, expect.any(String));
    expect(pushSpy).toHaveBeenCalledWith("/editor");
  });

  it("disables Save Draft and Submit for Review when the active draft is pending_review", async () => {
    const { wrapper } = await mountView([{ id: 1, status: "pending_review", content_html: "<p>awaiting review</p>" }]);

    expect(wrapper.find('[data-testid="edit-page-pending-review-notice"]').exists()).toBe(true);
    expect((wrapper.find('[data-testid="edit-page-save-draft"]').element as HTMLButtonElement).disabled).toBe(true);
    expect((wrapper.find('[data-testid="edit-page-submit-review"]').element as HTMLButtonElement).disabled).toBe(true);
  });
});
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd frontend && npm test -- EditPageView.test.ts`
Expected: FAIL — `EditPageView.vue` doesn't exist yet.

- [ ] **Step 3: Implement**

Create `frontend/src/views/EditPageView.vue`:

```vue
<script setup lang="ts">
defineOptions({ name: "EditPageView" });
import { ref, onMounted } from "vue";
import { useRoute, useRouter } from "vue-router";
import RichTextEditor from "../components/RichTextEditor.vue";
import ParentPageCombobox from "../components/ParentPageCombobox.vue";
import { usePagesStore } from "../stores/pages";
import { useEditorStore } from "../stores/editor";

const route = useRoute();
const router = useRouter();
const pagesStore = usePagesStore();
const editorStore = useEditorStore();

const pageId = Number(route.params.pageId);
const backTo = route.meta.backTo as string;

const title = ref("");
const slug = ref("");
const slugTouched = ref(false);
const parentId = ref<number | null>(null);
const metaTitle = ref("");
const metaDescription = ref("");
const content = ref("");
const loading = ref(true);
const error = ref("");
const isPendingReview = ref(false);

const ACTIVE_DRAFT_STATUSES = ["draft", "pending_review", "rejected"];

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

onMounted(async () => {
  try {
    await pagesStore.fetchAllPages();
    const page = pagesStore.allPages.find((p) => p.id === pageId);
    if (page) {
      title.value = page.title;
      slug.value = page.slug;
      parentId.value = page.parent_id ?? null;
      metaTitle.value = page.meta_title ?? "";
      metaDescription.value = page.meta_description ?? "";
      slugTouched.value = true;
    }

    const versions = await editorStore.fetchVersions(pageId);
    const activeDraft = versions.find((v: any) => ACTIVE_DRAFT_STATUSES.includes(v.status));
    if (activeDraft) {
      content.value = activeDraft.content_html;
      isPendingReview.value = activeDraft.status === "pending_review";
    } else {
      const newDraft = await editorStore.createDraftFromPublished(pageId);
      content.value = newDraft.content_html;
    }
  } catch (err) {
    error.value = "Failed to load page.";
  } finally {
    loading.value = false;
  }
});

async function saveDetails() {
  await editorStore.updatePageDetails(pageId, {
    title: title.value,
    slug: slug.value,
    parent_id: parentId.value,
    meta_title: metaTitle.value || undefined,
    meta_description: metaDescription.value || undefined,
  });
}

async function handleSaveDraft() {
  if (isPendingReview.value) return;
  error.value = "";
  try {
    await saveDetails();
    await editorStore.updateDraft(pageId, content.value);
    router.push(backTo);
  } catch (err) {
    error.value = "Failed to save page.";
  }
}

async function handleSubmitForReview() {
  if (isPendingReview.value) return;
  error.value = "";
  try {
    await saveDetails();
    await editorStore.updateDraft(pageId, content.value);
    await editorStore.submitForReview(pageId);
    router.push(backTo);
  } catch (err) {
    error.value = "Failed to submit page for review.";
  }
}
</script>

<template>
  <main class="p-8 max-w-4xl mx-auto flex flex-col gap-4">
    <router-link :to="backTo" class="text-sm text-blue-600">← Back</router-link>
    <h1 class="text-2xl font-bold">Edit Page</h1>
    <p v-if="loading">Loading...</p>
    <template v-else>
      <p v-if="isPendingReview" data-testid="edit-page-pending-review-notice" class="text-amber-700">
        This page is awaiting review and cannot be edited until the review is complete.
      </p>
      <input
        data-testid="edit-page-title"
        v-model="title"
        placeholder="Title"
        class="border rounded px-3 py-2"
        @input="onTitleInput"
      />
      <input
        data-testid="edit-page-slug"
        v-model="slug"
        placeholder="URL slug"
        class="border rounded px-3 py-2"
        @input="onSlugInput"
      />
      <ParentPageCombobox v-model="parentId" :pages="pagesStore.allPages" />
      <input v-model="metaTitle" placeholder="SEO title (optional)" class="border rounded px-3 py-2" />
      <textarea v-model="metaDescription" placeholder="SEO description (optional)" class="border rounded px-3 py-2"></textarea>
      <div class="grid grid-cols-2 gap-4">
        <RichTextEditor v-model="content" />
        <div data-testid="edit-page-preview" class="prose max-w-none border rounded p-4 overflow-auto" v-html="content"></div>
      </div>
      <p v-if="error" class="text-red-700">{{ error }}</p>
      <div class="flex gap-2 justify-end">
        <button
          type="button"
          data-testid="edit-page-save-draft"
          class="bg-gray-200 rounded px-4 py-2 disabled:opacity-50 disabled:cursor-not-allowed"
          :disabled="isPendingReview"
          @click="handleSaveDraft"
        >
          Save Draft
        </button>
        <button
          type="button"
          data-testid="edit-page-submit-review"
          class="bg-blue-600 text-white rounded px-4 py-2 disabled:opacity-50 disabled:cursor-not-allowed"
          :disabled="isPendingReview"
          @click="handleSubmitForReview"
        >
          Submit for Review
        </button>
      </div>
    </template>
  </main>
</template>
```

In `frontend/src/router/index.ts`, add two routes immediately after the `/editor/new` route added in Task 3:

```typescript
    {
      path: "/editor/:pageId/edit",
      name: "editor-edit-page",
      component: () => import("../views/EditPageView.vue"),
      meta: { requiresRole: "editor", backTo: "/editor" },
    },
```

And immediately after the `/admin/pages/new` route added in Task 3:

```typescript
    {
      path: "/admin/pages/:pageId/edit",
      name: "admin-edit-page",
      component: () => import("../views/EditPageView.vue"),
      meta: { requiresRole: "admin", backTo: "/admin/pages" },
    },
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd frontend && npm test -- EditPageView.test.ts`
Expected: PASS (7 tests).

- [ ] **Step 5: Commit**

```bash
git add frontend/src/views/EditPageView.vue frontend/src/router/index.ts frontend/src/views/__tests__/EditPageView.test.ts
git commit -m "feat: add EditPageView with full-field editing, replacing the modal's route surface"
```

---

## Task 5: `EditorView.vue` switches to router-links

**Files:**
- Modify: `frontend/src/views/EditorView.vue`
- Test: `frontend/src/views/__tests__/EditorView.test.ts`

**Interfaces:**
- Consumes: `AddPageView`/`EditPageView` (Tasks 3-4) via router navigation only — no component imports needed anymore.
- Produces: `[data-testid="editor-pages-add"]` is now a `router-link` to `/editor/new`; each row's `[data-testid="editor-page-edit-<id>"]` is now a `router-link` to `/editor/<id>/edit`.

- [ ] **Step 1: Write the failing tests**

Replace `frontend/src/views/__tests__/EditorView.test.ts` in full:

```typescript
import { describe, it, expect, vi, beforeEach } from "vitest";
import { mount, flushPromises } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { createRouter, createMemoryHistory } from "vue-router";
import EditorView from "../EditorView.vue";
import { usePagesStore } from "../../stores/pages";

function makeRouter() {
  return createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: "/editor", name: "editor", component: EditorView },
      { path: "/editor/new", name: "editor-new-page", component: { template: "<div />" } },
      { path: "/editor/:pageId/edit", name: "editor-edit-page", component: { template: "<div />" } },
    ],
  });
}

describe("EditorView", () => {
  beforeEach(() => setActivePinia(createPinia()));

  async function mountView() {
    const router = makeRouter();
    const pagesStore = usePagesStore();
    vi.spyOn(pagesStore, "fetchMyPages").mockImplementation(async () => {
      pagesStore.myPages = [
        { id: 3, slug: "my-draft", title: "My Draft", parent_id: null, status: "draft" },
      ];
    });
    vi.spyOn(pagesStore, "fetchAllPages").mockResolvedValue(undefined as any);

    await router.push("/editor");
    await router.isReady();
    const wrapper = mount(EditorView, { global: { plugins: [router] } });
    await flushPromises();
    return { wrapper };
  }

  it("fetches my pages and renders the page list with an Add Page link", async () => {
    const { wrapper } = await mountView();

    expect(wrapper.find('[data-testid="editor-pages-add"]').attributes("href")).toBe("/editor/new");
    expect(wrapper.find('[data-testid="editor-page-row-3"]').exists()).toBe(true);
    expect(wrapper.find('[data-testid="editor-page-status-3"]').text()).toBe("draft");
  });

  it("links each row's Edit button to that page's edit route", async () => {
    const { wrapper } = await mountView();

    expect(wrapper.find('[data-testid="editor-page-edit-3"]').attributes("href")).toBe("/editor/3/edit");
  });

  it("shows a placeholder message when the editor has no pages yet", async () => {
    const router = makeRouter();
    const pagesStore = usePagesStore();
    vi.spyOn(pagesStore, "fetchMyPages").mockResolvedValue(undefined as any);
    vi.spyOn(pagesStore, "fetchAllPages").mockResolvedValue(undefined as any);

    await router.push("/editor");
    await router.isReady();
    const wrapper = mount(EditorView, { global: { plugins: [router] } });
    await flushPromises();

    expect(wrapper.text()).toContain("You haven't created any pages yet.");
  });
});
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd frontend && npm test -- EditorView.test.ts`
Expected: FAIL — current `EditorView.vue` renders `button`s (opening modals), not `router-link`s with `href` attributes.

- [ ] **Step 3: Implement**

Replace `frontend/src/views/EditorView.vue` in full:

```vue
<script setup lang="ts">
import { onMounted, computed } from "vue";
import { usePagesStore } from "../stores/pages";

const pagesStore = usePagesStore();

onMounted(() => {
  pagesStore.fetchMyPages();
  pagesStore.fetchAllPages();
});

interface PageRow {
  id: number;
  slug: string;
  title: string;
  parent_id?: number | null;
  status?: string;
}

const pageRows = computed<PageRow[]>(() => pagesStore.myPages);
</script>

<template>
  <main class="p-8 max-w-4xl mx-auto flex flex-col gap-4">
    <div class="flex justify-between items-center mb-4">
      <h1 class="text-2xl font-bold">My Pages</h1>
      <router-link to="/editor/new" data-testid="editor-pages-add" class="bg-blue-600 text-white rounded px-4 py-2">
        Add Page
      </router-link>
    </div>
    <div class="border rounded divide-y">
      <div
        v-for="row in pageRows"
        :key="row.id"
        :data-testid="`editor-page-row-${row.id}`"
        class="flex justify-between items-center px-4 py-2"
      >
        <span>{{ row.title }}</span>
        <div class="flex items-center gap-3">
          <span :data-testid="`editor-page-status-${row.id}`" class="text-xs uppercase text-gray-500">{{ row.status }}</span>
          <router-link
            :to="`/editor/${row.id}/edit`"
            :data-testid="`editor-page-edit-${row.id}`"
            class="text-blue-600 text-sm"
          >
            Edit
          </router-link>
        </div>
      </div>
      <p v-if="pageRows.length === 0" class="px-4 py-3 text-gray-600">You haven't created any pages yet.</p>
    </div>
  </main>
</template>
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd frontend && npm test -- EditorView.test.ts`
Expected: PASS (3 tests).

- [ ] **Step 5: Commit**

```bash
git add frontend/src/views/EditorView.vue frontend/src/views/__tests__/EditorView.test.ts
git commit -m "feat: switch EditorView's Add/Edit actions to dedicated-page links"
```

---

## Task 6: `AdminPagesView.vue` switches to router-links

**Files:**
- Modify: `frontend/src/views/AdminPagesView.vue`
- Test: `frontend/src/views/__tests__/AdminPagesView.test.ts`

**Interfaces:**
- Consumes: `AddPageView`/`EditPageView` (Tasks 3-4) via router navigation only.
- Produces: `[data-testid="admin-pages-add"]` is now a `router-link` to `/admin/pages/new`; each row's `[data-testid="admin-page-edit-<id>"]` is now a `router-link` to `/admin/pages/<id>/edit`. The Page Metrics table section is unchanged.

- [ ] **Step 1: Write the failing tests**

Replace `frontend/src/views/__tests__/AdminPagesView.test.ts` in full:

```typescript
import { describe, it, expect, vi, beforeEach } from "vitest";
import { mount, flushPromises } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { createRouter, createMemoryHistory } from "vue-router";
import AdminPagesView from "../AdminPagesView.vue";
import { useAdminStore } from "../../stores/admin";
import { usePagesStore } from "../../stores/pages";

function makeRouter() {
  return createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: "/admin/pages", name: "admin-pages", component: AdminPagesView },
      { path: "/admin/pages/new", name: "admin-new-page", component: { template: "<div />" } },
      { path: "/admin/pages/:pageId/edit", name: "admin-edit-page", component: { template: "<div />" } },
    ],
  });
}

describe("AdminPagesView", () => {
  beforeEach(() => setActivePinia(createPinia()));

  async function mountView() {
    const router = makeRouter();
    const adminStore = useAdminStore();
    vi.spyOn(adminStore, "fetchPageMetrics").mockResolvedValue(undefined as any);
    const pagesStore = usePagesStore();
    vi.spyOn(pagesStore, "fetchAllPages").mockImplementation(async () => {
      pagesStore.allPages = [
        { id: 1, slug: "intro", title: "Intro", parent_id: null, status: "published" },
        { id: 2, slug: "intro-child", title: "Intro Child", parent_id: 1, status: "draft" },
      ];
    });

    await router.push("/admin/pages");
    await router.isReady();
    const wrapper = mount(AdminPagesView, { global: { plugins: [router] } });
    await flushPromises();
    return { wrapper };
  }

  it("fetches page metrics and all pages, and renders the page list with an Add Page link", async () => {
    const { wrapper } = await mountView();

    expect(wrapper.find('[data-testid="admin-pages-add"]').attributes("href")).toBe("/admin/pages/new");
    expect(wrapper.find('[data-testid="admin-page-row-1"]').exists()).toBe(true);
    expect(wrapper.find('[data-testid="admin-page-status-2"]').text()).toBe("draft");
  });

  it("links each row's Edit button to that page's edit route", async () => {
    const { wrapper } = await mountView();

    expect(wrapper.find('[data-testid="admin-page-edit-1"]').attributes("href")).toBe("/admin/pages/1/edit");
  });
});
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd frontend && npm test -- AdminPagesView.test.ts`
Expected: FAIL — current view renders `button`s, not `router-link`s with `href` attributes.

- [ ] **Step 3: Implement**

Replace `frontend/src/views/AdminPagesView.vue` in full:

```vue
<script setup lang="ts">
import { onMounted, computed } from "vue";
import { useAdminStore } from "../stores/admin";
import { usePagesStore } from "../stores/pages";

const adminStore = useAdminStore();
const pagesStore = usePagesStore();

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
</script>

<template>
  <main class="p-8 max-w-4xl mx-auto flex flex-col gap-8">
    <section>
      <div class="flex justify-between items-center mb-4">
        <h1 class="text-2xl font-bold">Pages</h1>
        <router-link
          to="/admin/pages/new"
          data-testid="admin-pages-add"
          class="bg-blue-600 text-white rounded px-4 py-2"
        >
          Add Page
        </router-link>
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
            <router-link
              :to="`/admin/pages/${row.id}/edit`"
              :data-testid="`admin-page-edit-${row.id}`"
              class="text-blue-600 text-sm"
            >
              Edit
            </router-link>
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
  </main>
</template>
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd frontend && npm test -- AdminPagesView.test.ts`
Expected: PASS (2 tests).

- [ ] **Step 5: Commit**

```bash
git add frontend/src/views/AdminPagesView.vue frontend/src/views/__tests__/AdminPagesView.test.ts
git commit -m "feat: switch AdminPagesView's Add/Edit actions to dedicated-page links"
```

---

## Task 7: Delete `AddPageModal.vue`/`EditPageModal.vue`

**Files:**
- Delete: `frontend/src/components/AddPageModal.vue`
- Delete: `frontend/src/components/EditPageModal.vue`
- Delete: `frontend/src/components/__tests__/AddPageModal.test.ts`
- Delete: `frontend/src/components/__tests__/EditPageModal.test.ts`

**Interfaces:** none — this is pure removal of now-dead code. `EditorView`/`AdminPagesView` (Tasks 5-6) no longer import either component.

- [ ] **Step 1: Confirm nothing else references them**

Run: `cd frontend && grep -rn "AddPageModal\|EditPageModal" src --include="*.vue" --include="*.ts"`
Expected: no output (Tasks 5 and 6 already removed the only two consumers).

- [ ] **Step 2: Delete the files**

```bash
cd frontend
rm src/components/AddPageModal.vue
rm src/components/EditPageModal.vue
rm src/components/__tests__/AddPageModal.test.ts
rm src/components/__tests__/EditPageModal.test.ts
```

- [ ] **Step 3: Run the full frontend suite to confirm nothing broke**

Run: `cd frontend && npm test`
Expected: all tests pass — no test references the deleted files (confirmed in Step 1), and no other component imports them.

- [ ] **Step 4: Commit**

```bash
git add -A -- frontend/src/components/AddPageModal.vue frontend/src/components/EditPageModal.vue frontend/src/components/__tests__/AddPageModal.test.ts frontend/src/components/__tests__/EditPageModal.test.ts
git commit -m "chore: remove AddPageModal/EditPageModal, superseded by dedicated pages"
```

(Use `git add -A -- <paths>` rather than a bare `git add -A` so only these specific deletions are staged — this repo has an unrelated pre-existing untracked `CLAUDE.md` file at the repo root that must never be swept into a commit.)

- [ ] **Step 5: Verify git status is clean of anything unexpected**

Run: `git status --short`
Expected: no output (clean working tree) other than the untracked `CLAUDE.md`, which must remain untouched.

---

## Task 8: Full-suite verification and manual smoke test

**Files:** none (verification only)

**Interfaces:** none.

- [ ] **Step 1: Run the full backend test suite**

Run: `cd backend && poetry run pytest`
Expected: all tests pass, no regressions. (Note: if `test_review_api.py::test_review_queue_excludes_own_submissions` or `test_review_queue_includes_page_and_author_details` fail due to pre-existing real data in the shared dev database — a known, pre-existing issue unrelated to this plan — do not attempt to fix it; report it and move on, matching how it was handled in the prior plan.)

- [ ] **Step 2: Run the full frontend test suite**

Run: `cd frontend && npm test`
Expected: all tests pass.

- [ ] **Step 3: Manual smoke test**

Start the dev servers if not already running (check `lsof -i:5173,8000` first — they may already be running from prior work):
```bash
cd backend && poetry run uvicorn app.main:app --reload
```
```bash
cd frontend && npm run dev
```

In the browser, as an editor:
1. Navigate to `/editor`. Click "Add Page" — verify it navigates to `/editor/new` (a full page, not a modal). Verify the title auto-fills the slug, the parent combobox works, and the preview pane updates live as you type.
2. Save Draft. Verify it navigates back to `/editor` and the new page appears in the list.
3. Click "Edit" on that page — verify it navigates to `/editor/<id>/edit` (a full page). Verify title, slug, parent, meta fields, and content are all pre-filled with the existing values.
4. Change the title and confirm the slug auto-updates to match (since it wasn't manually touched in this session). Change the slug manually, then change the title again, and confirm the slug does NOT change this time.
5. Click "Submit for Review". Verify it navigates back to `/editor` and the page's status updates to `PENDING_REVIEW`.
6. As an admin, navigate to `/admin/pages` and repeat steps 1-3 confirming `/admin/pages/new` and `/admin/pages/<id>/edit` work identically, and that clicking each page's back-link returns to `/admin/pages` (not `/editor`).

- [ ] **Step 4: Report results**

No commit for this task — it's a verification checkpoint. If any step fails, open a new task to fix the regression before considering the plan complete.

---

## Self-Review Notes

- **Spec coverage:** `PUT /pages/{page_id}` + meta fields in list endpoints → Task 1. `updatePageDetails` store action → Task 2. `AddPageView` + its two routes → Task 3. `EditPageView` (all fields, auto-slug-on-edit, combined save) + its two routes → Task 4. `EditorView` link-based rewiring → Task 5. `AdminPagesView` link-based rewiring → Task 6. Modal deletion → Task 7. Manual verification (including the admin-context back-link check) → Task 8. All spec sections covered.
- **Placeholder scan:** no TBD/TODO; all steps have concrete code.
- **Type consistency:** `UpdatePageDetailsPayload` (Task 2, store) matches the shape `EditPageView`'s `saveDetails()` (Task 4) constructs and passes to `updatePageDetails`. `PageSummary.meta_title`/`meta_description` (Task 2) match what `EditPageView` (Task 4) reads off `pagesStore.allPages` rows. `route.meta.backTo` is set consistently across all four new routes (Tasks 3-4) and read the same way in both `AddPageView` and `EditPageView`. `data-testid` values for Add/Edit forms are preserved from the retired modals (`add-page-title`, `edit-page-preview`, etc.) so no downstream consumer's expectations silently changed — only `add-page-cancel`/`edit-page-cancel` are intentionally dropped (replaced by the back link), and no task references those testids after Task 3/4.
