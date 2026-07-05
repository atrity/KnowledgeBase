# Editor Page List, Live Preview, and Upload Fix Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Give editors a page-list workflow (view their own pages, add new ones, edit existing ones) matching what admins/reviewers already have; add a live split-pane HTML preview to the page create/edit modals for everyone; fix image upload by standing up a local MinIO service.

**Architecture:** Backend adds one read endpoint (`GET /pages/mine`, filtered by `created_by`). Frontend adds `myPages`/`fetchMyPages` to the existing `pages` store, adds a preview pane to the two existing content-editing modals (`AddPageModal`, `EditPageModal`) without touching their logic, and replaces the bare-form `EditorView` with a page list that reuses those modals exactly as `AdminPagesView` already does. A new `docker-compose.yml` runs MinIO locally so the already-correct (and already-tested) upload code has something to talk to.

**Tech Stack:** FastAPI + SQLModel + pytest (backend), Vue 3 `<script setup>` + Pinia + Vitest + `@vue/test-utils` (frontend), Docker Compose + MinIO (local infra). No new application dependencies.

## Global Constraints

- Dependency management is Poetry only (backend); no bare pip/venv. Run backend commands from `backend/`.
- Backend tests require a real PostgreSQL database via `DATABASE_URL` in `backend/.env` — no mocks/sqlite. Run via `poetry run pytest`.
- No Alembic — schema changes (none needed here) picked up by `create_all()` on next `init_db()`.
- Frontend tests run via `npm test` (vitest) from `frontend/`.
- `AddPageModal`/`EditPageModal`'s existing logic (slugify, `handleSaveDraft`, `handleSubmitForReview`, `isPendingReview` gating) must not change — the preview pane is a template-only addition.
- The preview pane needs no extra sanitization step — it's the authenticated user's own in-browser preview of content they're actively editing, not persisted or served until an action is taken (same reasoning already applied to `ReviewDetailView`).
- `backend/.env`'s existing S3 credentials (`S3_ENDPOINT_URL=http://localhost:9000`, `S3_BUCKET=knowledge-base-uploads`, `S3_ACCESS_KEY=minioadmin`, `S3_SECRET_KEY=minioadmin`) must match the docker-compose MinIO service exactly — no `.env` changes needed if the compose file uses these same values.
- Full spec: `docs/superpowers/specs/2026-07-05-editor-page-list-and-live-preview-design.md`.

---

## Task 1: `GET /pages/mine` endpoint

**Files:**
- Modify: `backend/app/api/pages.py` (add route; place after `list_all_pages`, e.g. after its closing, before `@router.get("/search")`)
- Test: `backend/tests/test_pages_api.py`

**Interfaces:**
- Produces: `GET /pages/mine` → `{"pages": [{"id": int, "slug": str, "title": str, "parent_id": int | None, "status": str}]}`, filtered to `Page.created_by == user.id`, using the same status computation as `list_all_pages` (`"published"` / active-draft status / `"no_content"`). Role-gated to `editor`/`reviewer`/`admin`.
- Consumes: existing `_active_draft(session, page_id)` and `_published_version(session, page_id)` helpers already defined in `backend/app/api/pages.py`.

- [ ] **Step 1: Write the failing tests**

Append to `backend/tests/test_pages_api.py`:

```python
def test_pages_mine_returns_only_own_pages_with_computed_status(session):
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


def test_pages_mine_rejects_viewer_role(session):
    viewer = User(email="mine-viewer@example.com", hashed_password=hash_password("pw"))
    session.add(viewer)
    session.commit()
    session.refresh(viewer)
    client = _client(session)

    response = client.get("/pages/mine", headers={"Authorization": f"Bearer {create_access_token(viewer.id)}"})
    assert response.status_code == 403
```

`User`, `hash_password`, `create_access_token`, `Role`, `UserRole`, `select` are already imported at the top of `backend/tests/test_pages_api.py` (used by earlier tests in this file) — no new imports needed.

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd backend && poetry run pytest tests/test_pages_api.py -k "pages_mine" -v`
Expected: FAIL with 404 (route doesn't exist yet).

- [ ] **Step 3: Implement the endpoint**

In `backend/app/api/pages.py`, add this route immediately after `list_all_pages` (after its `return {"pages": result}`, before `@router.get("/search")`):

```python
@router.get("/mine")
def list_my_pages(
    session: Session = Depends(get_session),
    user: User = Depends(get_current_user),
    _: None = Depends(require_roles("editor", "reviewer", "admin")),
):
    pages = session.exec(select(Page).where(Page.created_by == user.id)).all()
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
            },
        )
    return {"pages": result}
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd backend && poetry run pytest tests/test_pages_api.py -v`
Expected: all PASS, including the 2 new tests and every pre-existing test in the file.

- [ ] **Step 5: Commit**

```bash
git add backend/app/api/pages.py backend/tests/test_pages_api.py
git commit -m "feat: add GET /pages/mine endpoint scoped to the caller's own pages"
```

---

## Task 2: `pages` store — `myPages` + `fetchMyPages`

**Files:**
- Modify: `frontend/src/stores/pages.ts`
- Test: `frontend/src/stores/__tests__/pages.test.ts`

**Interfaces:**
- Produces: `usePagesStore().myPages: PageSummary[]`; `usePagesStore().fetchMyPages(): Promise<void>`.
- Consumes: `apiClient.get("/pages/mine")` → `{ data: { pages: PageSummary[] } }`.

- [ ] **Step 1: Write the failing test**

Add to `frontend/src/stores/__tests__/pages.test.ts` (inside the existing `describe("pages store", ...)` block):

```typescript
  it("fetchMyPages populates myPages from the API", async () => {
    (apiClient.get as any).mockResolvedValueOnce({
      data: {
        pages: [{ id: 5, slug: "my-page", title: "My Page", parent_id: null, status: "draft" }],
      },
    });
    const store = usePagesStore();
    await store.fetchMyPages();
    expect(store.myPages).toHaveLength(1);
    expect(store.myPages[0].slug).toBe("my-page");
  });
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd frontend && npm test -- pages.test.ts`
Expected: FAIL with `store.fetchMyPages is not a function`.

- [ ] **Step 3: Implement**

In `frontend/src/stores/pages.ts`, update the state shape and add the action, mirroring the existing `allPages`/`fetchAllPages` pair exactly:

```typescript
interface PagesState {
  tree: PageSummary[];
  allPages: PageSummary[];
  myPages: PageSummary[];
  current: { page: PageDetail; version: PageVersionDetail } | null;
}

export const usePagesStore = defineStore("pages", {
  state: (): PagesState => ({ tree: [], allPages: [], myPages: [], current: null }),
```

Add alongside `fetchAllPages`:

```typescript
    async fetchMyPages() {
      const response = await apiClient.get("/pages/mine");
      this.myPages = response.data.pages;
    },
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd frontend && npm test -- pages.test.ts`
Expected: PASS (all tests in file).

- [ ] **Step 5: Commit**

```bash
git add frontend/src/stores/pages.ts frontend/src/stores/__tests__/pages.test.ts
git commit -m "feat: add myPages/fetchMyPages to the pages store"
```

---

## Task 3: Split-pane preview in `AddPageModal.vue`

**Files:**
- Modify: `frontend/src/components/AddPageModal.vue`
- Test: `frontend/src/components/__tests__/AddPageModal.test.ts`

**Interfaces:**
- Produces: a new `[data-testid="add-page-preview"]` element in the template, rendering `v-html` bound to the same `content` ref the `RichTextEditor` writes to.
- Consumes: no new props/emits — purely a template addition around the existing `content` ref.

- [ ] **Step 1: Write the failing test**

Add to `frontend/src/components/__tests__/AddPageModal.test.ts` (inside the existing `describe("AddPageModal", ...)` block):

```typescript
  it("renders a live preview pane that mirrors the editor content", async () => {
    const wrapper = mount(AddPageModal, { props: { pages } });
    expect(wrapper.find('[data-testid="add-page-preview"]').html()).toContain("Start writing...");

    const editor = wrapper.findComponent({ name: "RichTextEditor" });
    await editor.vm.$emit("update:modelValue", "<p>live preview check</p>");
    await wrapper.vm.$nextTick();

    expect(wrapper.find('[data-testid="add-page-preview"]').html()).toContain("live preview check");
  });
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd frontend && npm test -- AddPageModal.test.ts`
Expected: FAIL — no `[data-testid="add-page-preview"]` element exists yet.

- [ ] **Step 3: Implement**

In `frontend/src/components/AddPageModal.vue`, replace the single `<RichTextEditor v-model="content" />` line in the template with a two-pane grid:

```html
      <div class="grid grid-cols-2 gap-4">
        <RichTextEditor v-model="content" />
        <div data-testid="add-page-preview" class="prose max-w-none border rounded p-4" v-html="content"></div>
      </div>
```

No changes to `<script setup>` — `content` already exists as a ref and is already bound via `v-model` on `RichTextEditor`.

- [ ] **Step 4: Run test to verify it passes**

Run: `cd frontend && npm test -- AddPageModal.test.ts`
Expected: PASS (all tests in file, including the new one).

- [ ] **Step 5: Commit**

```bash
git add frontend/src/components/AddPageModal.vue frontend/src/components/__tests__/AddPageModal.test.ts
git commit -m "feat: add live preview pane to AddPageModal"
```

---

## Task 4: Split-pane preview in `EditPageModal.vue`

**Files:**
- Modify: `frontend/src/components/EditPageModal.vue`
- Test: `frontend/src/components/__tests__/EditPageModal.test.ts`

**Interfaces:**
- Produces: a new `[data-testid="edit-page-preview"]` element, rendering `v-html` bound to the same `content` ref the `RichTextEditor` writes to.
- Consumes: no new props/emits — template addition only.

- [ ] **Step 1: Write the failing test**

Add to `frontend/src/components/__tests__/EditPageModal.test.ts` (inside the existing `describe("EditPageModal", ...)` block):

```typescript
  it("renders a live preview pane that mirrors the editor content", async () => {
    const editorStore = useEditorStore();
    vi.spyOn(editorStore, "fetchVersions").mockResolvedValue([
      { id: 2, status: "draft", content_html: "<p>current draft</p>" },
    ]);

    const wrapper = mount(EditPageModal, { props: { page: { id: 7, title: "Test Page", status: "draft" } } });
    await flushPromises();

    expect(wrapper.find('[data-testid="edit-page-preview"]').html()).toContain("current draft");

    const editor = wrapper.findComponent({ name: "RichTextEditor" });
    await editor.vm.$emit("update:modelValue", "<p>edited preview check</p>");
    await wrapper.vm.$nextTick();

    expect(wrapper.find('[data-testid="edit-page-preview"]').html()).toContain("edited preview check");
  });
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd frontend && npm test -- EditPageModal.test.ts`
Expected: FAIL — no `[data-testid="edit-page-preview"]` element exists yet.

- [ ] **Step 3: Implement**

In `frontend/src/components/EditPageModal.vue`, replace the single `<RichTextEditor v-model="content" />` line (inside the `v-else` template block, after the pending-review notice paragraph) with:

```html
        <div class="grid grid-cols-2 gap-4">
          <RichTextEditor v-model="content" />
          <div data-testid="edit-page-preview" class="prose max-w-none border rounded p-4" v-html="content"></div>
        </div>
```

No changes to `<script setup>`.

- [ ] **Step 4: Run test to verify it passes**

Run: `cd frontend && npm test -- EditPageModal.test.ts`
Expected: PASS (all tests in file, including the new one and the pre-existing `pending_review` disabled-buttons test).

- [ ] **Step 5: Commit**

```bash
git add frontend/src/components/EditPageModal.vue frontend/src/components/__tests__/EditPageModal.test.ts
git commit -m "feat: add live preview pane to EditPageModal"
```

---

## Task 5: `EditorView.vue` becomes a page list

**Files:**
- Modify: `frontend/src/views/EditorView.vue`
- Test: `frontend/src/views/__tests__/EditorView.test.ts` (new file)

**Interfaces:**
- Consumes: `usePagesStore().myPages`/`.fetchMyPages()`/`.allPages`/`.fetchAllPages()` (Task 2 and pre-existing); `AddPageModal`/`EditPageModal` (Tasks 3-4, now with preview panes, same props/emits as before — `AddPageModal` takes `{pages}` and emits `close`/`created`, `EditPageModal` takes `{page: {id, title, status}}` and emits `close`/`updated`).
- Produces: renders `[data-testid="editor-pages-add"]` button, one `[data-testid="editor-page-row-<id>"]` per item in `myPages` with a `[data-testid="editor-page-status-<id>"]` badge and a `[data-testid="editor-page-edit-<id>"]` button.

- [ ] **Step 1: Write the failing test**

Create `frontend/src/views/__tests__/EditorView.test.ts`:

```typescript
import { describe, it, expect, vi, beforeEach } from "vitest";
import { mount, flushPromises } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import EditorView from "../EditorView.vue";
import { usePagesStore } from "../../stores/pages";

describe("EditorView", () => {
  beforeEach(() => setActivePinia(createPinia()));

  it("fetches my pages and all pages, and renders the page list with an Add Page button", async () => {
    const pagesStore = usePagesStore();
    vi.spyOn(pagesStore, "fetchMyPages").mockImplementation(async () => {
      pagesStore.myPages = [
        { id: 3, slug: "my-draft", title: "My Draft", parent_id: null, status: "draft" },
      ];
    });
    vi.spyOn(pagesStore, "fetchAllPages").mockResolvedValue(undefined as any);

    const wrapper = mount(EditorView);
    await flushPromises();

    expect(wrapper.find('[data-testid="editor-pages-add"]').exists()).toBe(true);
    expect(wrapper.find('[data-testid="editor-page-row-3"]').exists()).toBe(true);
    expect(wrapper.find('[data-testid="editor-page-status-3"]').text()).toBe("draft");
  });

  it("opens the Add Page modal when the Add Page button is clicked", async () => {
    const pagesStore = usePagesStore();
    vi.spyOn(pagesStore, "fetchMyPages").mockResolvedValue(undefined as any);
    vi.spyOn(pagesStore, "fetchAllPages").mockResolvedValue(undefined as any);

    const wrapper = mount(EditorView);
    await flushPromises();
    await wrapper.find('[data-testid="editor-pages-add"]').trigger("click");

    expect(wrapper.findComponent({ name: "AddPageModal" }).exists()).toBe(true);
  });

  it("opens the Edit Page modal for a specific row when its Edit button is clicked", async () => {
    const pagesStore = usePagesStore();
    vi.spyOn(pagesStore, "fetchMyPages").mockImplementation(async () => {
      pagesStore.myPages = [{ id: 3, slug: "my-draft", title: "My Draft", parent_id: null, status: "draft" }];
    });
    vi.spyOn(pagesStore, "fetchAllPages").mockResolvedValue(undefined as any);

    const wrapper = mount(EditorView);
    await flushPromises();
    await wrapper.find('[data-testid="editor-page-edit-3"]').trigger("click");

    expect(wrapper.findComponent({ name: "EditPageModal" }).exists()).toBe(true);
  });
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd frontend && npm test -- EditorView.test.ts`
Expected: FAIL — current `EditorView.vue` has none of these elements (it's the old bare create form).

- [ ] **Step 3: Implement**

Replace `frontend/src/views/EditorView.vue` in full:

```vue
<script setup lang="ts">
import { onMounted, ref, computed } from "vue";
import { usePagesStore } from "../stores/pages";
import AddPageModal from "../components/AddPageModal.vue";
import EditPageModal from "../components/EditPageModal.vue";

const pagesStore = usePagesStore();

const showAddModal = ref(false);
const editingPage = ref<{ id: number; title: string; status: string } | null>(null);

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

function openEdit(page: PageRow) {
  editingPage.value = { id: page.id, title: page.title, status: page.status ?? "no_content" };
}

function onPageChanged() {
  pagesStore.fetchMyPages();
  pagesStore.fetchAllPages();
}
</script>

<template>
  <main class="p-8 max-w-4xl mx-auto flex flex-col gap-4">
    <div class="flex justify-between items-center mb-4">
      <h1 class="text-2xl font-bold">My Pages</h1>
      <button
        type="button"
        data-testid="editor-pages-add"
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
        :data-testid="`editor-page-row-${row.id}`"
        class="flex justify-between items-center px-4 py-2"
      >
        <span>{{ row.title }}</span>
        <div class="flex items-center gap-3">
          <span :data-testid="`editor-page-status-${row.id}`" class="text-xs uppercase text-gray-500">{{ row.status }}</span>
          <button
            type="button"
            :data-testid="`editor-page-edit-${row.id}`"
            class="text-blue-600 text-sm"
            @click="openEdit(row)"
          >
            Edit
          </button>
        </div>
      </div>
      <p v-if="pageRows.length === 0" class="px-4 py-3 text-gray-600">You haven't created any pages yet.</p>
    </div>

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

Note: this deliberately does not depth-indent rows by parent (unlike `AdminPagesView`'s tree view) since `myPages` is not a tree — it's a flat list of one editor's own pages, which may be scattered across many different parents in the wider page hierarchy. A flat list with each page's own title is the correct, simpler presentation here.

- [ ] **Step 4: Run test to verify it passes**

Run: `cd frontend && npm test -- EditorView.test.ts`
Expected: PASS (3 tests).

Then run the full frontend suite to check for regressions:

Run: `cd frontend && npm test`
Expected: all PASS.

- [ ] **Step 5: Commit**

```bash
git add frontend/src/views/EditorView.vue frontend/src/views/__tests__/EditorView.test.ts
git commit -m "feat: replace EditorView's bare create form with a page list"
```

---

## Task 6: MinIO docker-compose for local uploads

**Files:**
- Create: `docker-compose.yml` (repo root)

**Interfaces:** none (infra only, no application code changes).

- [ ] **Step 1: Create the compose file**

Create `docker-compose.yml` at the repository root (`/Users/gokulk/Develop/Python-Vue-Apps/KnowledgeBase/docker-compose.yml`):

```yaml
services:
  minio:
    image: minio/minio:latest
    command: server /data --console-address ":9001"
    environment:
      MINIO_ROOT_USER: minioadmin
      MINIO_ROOT_PASSWORD: minioadmin
    ports:
      - "9000:9000"
      - "9001:9001"
    volumes:
      - minio-data:/data
    healthcheck:
      test: ["CMD", "mc", "ready", "local"]
      interval: 5s
      timeout: 5s
      retries: 5

  minio-init:
    image: minio/mc:latest
    depends_on:
      minio:
        condition: service_healthy
    entrypoint: >
      /bin/sh -c "
      mc alias set local http://minio:9000 minioadmin minioadmin &&
      mc mb --ignore-existing local/knowledge-base-uploads
      "

volumes:
  minio-data:
```

These credentials (`minioadmin`/`minioadmin`) and the bucket name (`knowledge-base-uploads`) match `backend/.env`'s existing `S3_ACCESS_KEY`/`S3_SECRET_KEY`/`S3_BUCKET` values exactly — no `.env` changes are needed.

- [ ] **Step 2: Verify it starts and creates the bucket**

Run: `docker compose up -d`
Expected: both `minio` and `minio-init` containers start; `minio-init` logs show `mc: <bucket created successfully or already exists>` (or equivalent success output) and then the container exits (status `0`).

Run: `docker compose ps`
Expected: `minio` shows as running/healthy; `minio-init` shows as exited with code 0.

- [ ] **Step 3: Commit**

```bash
git add docker-compose.yml
git commit -m "feat: add MinIO docker-compose service for local image uploads"
```

---

## Task 7: Full-suite verification and manual smoke test

**Files:** none (verification only)

**Interfaces:** none.

- [ ] **Step 1: Run the full backend test suite**

Run: `cd backend && poetry run pytest`
Expected: all tests pass, no regressions.

- [ ] **Step 2: Run the full frontend test suite**

Run: `cd frontend && npm test`
Expected: all tests pass.

- [ ] **Step 3: Start MinIO and both dev servers**

```bash
docker compose up -d
cd backend && poetry run uvicorn app.main:app --reload
```
```bash
cd frontend && npm run dev
```

- [ ] **Step 4: Manual smoke test**

In the browser, log in as an editor and:
1. Navigate to `/editor`. Verify it now shows "My Pages" with an "Add Page" button instead of the old bare create form.
2. Click "Add Page". Verify the modal shows a two-pane layout: the rich-text editor on the left, a live preview on the right that updates as you type.
3. Click the "Image" toolbar button inside the editor, select a local image file. Verify the upload succeeds (no error) and the image appears in the editor content — this confirms the MinIO fix worked end-to-end.
4. Fill in a title (confirm the slug auto-fills), select a parent from the combobox (should list the *entire* page tree, not just your own pages), and click "Save Draft". Verify the new page appears in "My Pages" with a `DRAFT` badge.
5. Click "Edit" on that page. Verify the same two-pane editor/preview layout appears, pre-loaded with the saved content. Make an edit, confirm the preview updates live, then click "Submit for Review". Verify the page's status badge updates to `PENDING_REVIEW`.
6. Log in as a second editor account and confirm the first editor's pages do **not** appear in their "My Pages" list.
7. Log in as an admin and confirm `/admin/pages` still shows the tree-indented list of *all* pages (unaffected by this work) and that Add/Edit there also now show the two-pane preview layout.

- [ ] **Step 5: Report results**

No commit for this task — it's a verification checkpoint. If any step fails, open a new task to fix the regression before considering the plan complete.

---

## Self-Review Notes

- **Spec coverage:** `GET /pages/mine` → Task 1. `myPages`/`fetchMyPages` → Task 2. Preview pane in `AddPageModal` → Task 3. Preview pane in `EditPageModal` → Task 4. `EditorView` page list → Task 5. MinIO docker-compose → Task 6. Manual verification (including the upload fix and cross-editor isolation) → Task 7. All spec sections covered.
- **Placeholder scan:** no TBD/TODO; all steps have concrete code.
- **Type consistency:** `PageSummary` (already defined in `pages.ts`, used unchanged by `myPages`) matches usage in `EditorView`'s `PageRow` interface and template. `AddPageModal`/`EditPageModal`'s props/emits are unchanged by Tasks 3-4 (template-only diffs), so `EditorView` (Task 5) can consume them exactly as `AdminPagesView` already does. `data-testid` naming is consistent within each task (`add-page-preview`, `edit-page-preview`, `editor-page-row-<id>` etc.) and does not collide with existing `admin-page-*`/`review-detail-*` testids.
