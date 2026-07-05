# Public Version History with Restricted Rollback Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Let anonymous visitors see a page's publication history (which versions were published, when, and by whom) without logging in, while restricting "Roll back to this version" to logged-in Reviewers/Admins only (removing the page-owner exception).

**Architecture:** Backend adds one new public (no-auth) endpoint returning only published/superseded versions with a resolved "published by" email, and tightens the existing rollback endpoint's permission check to role-only. Frontend adds a store action for the new endpoint, switches `PageView.vue` to use it, and updates `VersionHistory.vue` to show who published each version and to gate the rollback button by the viewer's role.

**Tech Stack:** FastAPI + SQLModel + pytest (backend), Vue 3 `<script setup>` + Pinia + Vitest + `@vue/test-utils` (frontend). No new dependencies.

## Global Constraints

- Dependency management is Poetry only (backend); no bare pip/venv. Run backend commands from `backend/`.
- Backend tests require a real PostgreSQL database via `DATABASE_URL` in `backend/.env` — no mocks/sqlite. Run via `poetry run pytest`.
- No Alembic — no schema changes in this plan (no new columns).
- Frontend tests run via `npm test` (vitest) from `frontend/`.
- The existing `GET /pages/{page_id}/versions` endpoint (auth-gated, used by the content-editing flow) is NOT touched by this plan — only its *consumer in `PageView.vue`* changes, to a different, new endpoint.
- Draft/pending_review/rejected versions must never appear in the new public endpoint's response — only `published`/`superseded`.
- Full spec: `docs/superpowers/specs/2026-07-05-public-version-history-design.md`.

---

## Task 1: `GET /pages/{page_id}/version-history` public endpoint

**Files:**
- Modify: `backend/app/api/pages.py` (add route; place after `rollback`, before `POST /{page_id}/new-draft`)
- Test: `backend/tests/test_public_pages_api.py`

**Interfaces:**
- Produces: `GET /pages/{page_id}/version-history` → `{"version_history": [{"id": int, "version_number": int, "status": str, "created_at": str, "published_by": str | None}]}`. No authentication required. 404 if the page doesn't exist. Only `published`/`superseded` versions, ordered by `version_number` descending. `published_by` is the `User.email` for `PageVersion.reviewer_id`, or `None` if `reviewer_id` is `None`.
- Consumes: `User` model (already imported in `pages.py`).

- [ ] **Step 1: Write the failing tests**

Append to `backend/tests/test_public_pages_api.py`:

```python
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
```

`_client`, `Page`, `PageVersion`, `User`, `hash_password` are already imported at the top of `backend/tests/test_public_pages_api.py` (used by earlier tests in this file) — no new imports needed.

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd backend && poetry run pytest tests/test_public_pages_api.py -k "version_history" -v`
Expected: FAIL with 404 (route doesn't exist yet).

- [ ] **Step 3: Implement the endpoint**

In `backend/app/api/pages.py`, add this route immediately after `rollback` (after its `return {"version": version}`, before `@router.post("/{page_id}/new-draft", ...)`):

```python
@router.get("/{page_id}/version-history")
def public_version_history(
    page_id: int,
    session: Session = Depends(get_session),
):
    page = session.get(Page, page_id)
    if not page:
        raise HTTPException(status_code=404, detail="Page not found")
    versions = session.exec(
        select(PageVersion)
        .where(PageVersion.page_id == page_id)
        .where(PageVersion.status.in_(["published", "superseded"]))
        .order_by(PageVersion.version_number.desc())
    ).all()
    result = []
    for version in versions:
        published_by = None
        if version.reviewer_id is not None:
            reviewer = session.get(User, version.reviewer_id)
            published_by = reviewer.email if reviewer else None
        result.append(
            {
                "id": version.id,
                "version_number": version.version_number,
                "status": version.status,
                "created_at": version.created_at,
                "published_by": published_by,
            },
        )
    return {"version_history": result}
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd backend && poetry run pytest tests/test_public_pages_api.py -v`
Expected: all PASS, including the 3 new tests and every pre-existing test in the file.

- [ ] **Step 5: Commit**

```bash
git add backend/app/api/pages.py backend/tests/test_public_pages_api.py
git commit -m "feat: add public GET /pages/{id}/version-history endpoint"
```

---

## Task 2: Restrict rollback to reviewer/admin only

**Files:**
- Modify: `backend/app/api/pages.py` (`rollback` function)
- Test: `backend/tests/test_rollback_api.py`

**Interfaces:**
- Produces: `POST /pages/{page_id}/rollback/{version_id}` now returns 403 for any caller who is not a `reviewer` or `admin`, including the page's own owner/editor (previously allowed via ownership).
- Consumes: `get_user_roles(session, user.id)` (already imported in `pages.py`).

- [ ] **Step 1: Write the failing tests**

Append to `backend/tests/test_rollback_api.py` (add a `_reviewer` helper and an `_editor` helper alongside the existing `_admin` helper, following its exact pattern):

```python
def _reviewer(session):
    user = User(email="reviewer@example.com", hashed_password=hash_password("pw"))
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


def test_rollback_rejects_page_owner_who_is_only_an_editor(session):
    editor = _editor(session)
    page = Page(slug="owner-rollback-attempt", title="Owner Rollback", created_by=editor.id)
    session.add(page)
    session.commit()
    session.refresh(page)
    old_version = PageVersion(
        page_id=page.id, content_html="<p>old</p>", status="superseded", author_id=editor.id, version_number=1
    )
    new_version = PageVersion(
        page_id=page.id, content_html="<p>new</p>", status="published", author_id=editor.id, version_number=2
    )
    session.add(old_version)
    session.add(new_version)
    session.commit()
    session.refresh(old_version)

    client = _client(session)
    response = client.post(f"/pages/{page.id}/rollback/{old_version.id}", headers=_auth(editor))
    assert response.status_code == 403
    app.dependency_overrides.clear()


def test_rollback_allows_reviewer_who_does_not_own_the_page(session):
    editor = _editor(session)
    reviewer = _reviewer(session)
    page = Page(slug="reviewer-rollback", title="Reviewer Rollback", created_by=editor.id)
    session.add(page)
    session.commit()
    session.refresh(page)
    old_version = PageVersion(
        page_id=page.id, content_html="<p>old</p>", status="superseded", author_id=editor.id, version_number=1
    )
    new_version = PageVersion(
        page_id=page.id, content_html="<p>new</p>", status="published", author_id=editor.id, version_number=2
    )
    session.add(old_version)
    session.add(new_version)
    session.commit()
    session.refresh(old_version)

    client = _client(session)
    response = client.post(f"/pages/{page.id}/rollback/{old_version.id}", headers=_auth(reviewer))
    assert response.status_code == 200
    assert response.json()["version"]["status"] == "published"
    app.dependency_overrides.clear()
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd backend && poetry run pytest tests/test_rollback_api.py -v`
Expected: `test_rollback_rejects_page_owner_who_is_only_an_editor` FAILs (currently the owner exception lets it succeed with 200 instead of 403); `test_rollback_allows_reviewer_who_does_not_own_the_page` also FAILs (currently a non-owning reviewer without admin role gets 403 since only "admin" is checked, not "reviewer").

- [ ] **Step 3: Implement**

In `backend/app/api/pages.py`, replace the `rollback` function's permission check:

```python
    page = session.get(Page, page_id)
    if page.created_by != user.id:
        if "admin" not in get_user_roles(session, user.id):
            raise HTTPException(status_code=403, detail="Only the page owner or an admin can roll back")
```

with:

```python
    page = session.get(Page, page_id)
    roles = get_user_roles(session, user.id)
    if not ({"admin", "reviewer"} & roles):
        raise HTTPException(status_code=403, detail="Only a reviewer or admin can roll back")
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd backend && poetry run pytest tests/test_rollback_api.py -v`
Expected: all PASS, including the 2 new tests and the pre-existing `test_admin_can_publish_directly_bypassing_review`/`test_rollback_restores_superseded_version_immediately` tests.

Also run the full backend suite once to confirm no other test depended on the old owner-exception behavior:

Run: `cd backend && poetry run pytest`
Expected: all PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/app/api/pages.py backend/tests/test_rollback_api.py
git commit -m "fix: restrict page rollback to reviewer/admin, remove owner exception"
```

---

## Task 3: `pages` store — `fetchPublicVersionHistory`

**Files:**
- Modify: `frontend/src/stores/pages.ts`
- Test: `frontend/src/stores/__tests__/pages.test.ts`

**Interfaces:**
- Produces: `usePagesStore().fetchPublicVersionHistory(pageId: number): Promise<Array<{id: number; version_number: number; status: string; created_at: string; published_by: string | null}>>` — calls `GET /pages/{pageId}/version-history`, returns `response.data.version_history`. Does not mutate any store state (mirrors the existing `fetchVersionHistory`'s return-only pattern).
- Consumes: `apiClient.get` (already imported in `pages.ts`).

- [ ] **Step 1: Write the failing test**

Add to `frontend/src/stores/__tests__/pages.test.ts` (inside the existing `describe("pages store", ...)` block):

```typescript
  it("fetchPublicVersionHistory returns the published/superseded version list", async () => {
    (apiClient.get as any).mockResolvedValueOnce({
      data: {
        version_history: [
          { id: 1, version_number: 2, status: "published", created_at: "2026-07-05T09:00:00Z", published_by: "reviewer@example.com" },
        ],
      },
    });
    const store = usePagesStore();
    const history = await store.fetchPublicVersionHistory(42);
    expect(apiClient.get).toHaveBeenCalledWith("/pages/42/version-history");
    expect(history).toHaveLength(1);
    expect(history[0].published_by).toBe("reviewer@example.com");
  });
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd frontend && npm test -- pages.test.ts`
Expected: FAIL with `store.fetchPublicVersionHistory is not a function`.

- [ ] **Step 3: Implement**

In `frontend/src/stores/pages.ts`, add alongside the existing `fetchVersionHistory` action:

```typescript
    async fetchPublicVersionHistory(pageId: number) {
      const response = await apiClient.get(`/pages/${pageId}/version-history`);
      return response.data.version_history;
    },
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd frontend && npm test -- pages.test.ts`
Expected: PASS (all tests in file).

- [ ] **Step 5: Commit**

```bash
git add frontend/src/stores/pages.ts frontend/src/stores/__tests__/pages.test.ts
git commit -m "feat: add fetchPublicVersionHistory to the pages store"
```

---

## Task 4: `VersionHistory.vue` — published-by display + role-gated rollback

**Files:**
- Modify: `frontend/src/components/VersionHistory.vue`
- Test: `frontend/src/components/__tests__/VersionHistory.test.ts`

**Interfaces:**
- Consumes: `useAuthStore().hasRole(role: string): boolean` (pre-existing, unchanged).
- Produces: `VersionSummary` gains `published_by: string | null`. Component renders `— published by {{ published_by }}` when truthy. The rollback button (`data-testid="rollback-<id>"`) now only renders when `version.status === "superseded"` AND the current user has the `reviewer` or `admin` role.

- [ ] **Step 1: Write the failing tests**

Replace `frontend/src/components/__tests__/VersionHistory.test.ts` in full:

```typescript
import { describe, it, expect, beforeEach } from "vitest";
import { mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import VersionHistory from "../VersionHistory.vue";
import { useAuthStore } from "../../stores/auth";

describe("VersionHistory", () => {
  beforeEach(() => setActivePinia(createPinia()));

  it("shows who published each version when published_by is set", async () => {
    const wrapper = mount(VersionHistory, {
      props: {
        versions: [
          { id: 10, version_number: 1, status: "superseded", created_at: "2026-01-01T00:00:00Z", published_by: "reviewer@example.com" },
        ],
      },
    });
    expect(wrapper.text()).toContain("published by reviewer@example.com");
  });

  it("omits the published-by text when published_by is null", async () => {
    const wrapper = mount(VersionHistory, {
      props: {
        versions: [
          { id: 10, version_number: 1, status: "published", created_at: "2026-01-01T00:00:00Z", published_by: null },
        ],
      },
    });
    expect(wrapper.text()).not.toContain("published by");
  });

  it("shows the rollback button on a superseded version for a reviewer", async () => {
    const authStore = useAuthStore();
    authStore.roles = ["reviewer"];
    const wrapper = mount(VersionHistory, {
      props: {
        versions: [
          { id: 10, version_number: 1, status: "superseded", created_at: "2026-01-01T00:00:00Z", published_by: null },
        ],
      },
    });
    expect(wrapper.find('[data-testid="rollback-10"]').exists()).toBe(true);
  });

  it("shows the rollback button on a superseded version for an admin", async () => {
    const authStore = useAuthStore();
    authStore.roles = ["admin"];
    const wrapper = mount(VersionHistory, {
      props: {
        versions: [
          { id: 10, version_number: 1, status: "superseded", created_at: "2026-01-01T00:00:00Z", published_by: null },
        ],
      },
    });
    expect(wrapper.find('[data-testid="rollback-10"]').exists()).toBe(true);
  });

  it("hides the rollback button for an anonymous visitor", async () => {
    const wrapper = mount(VersionHistory, {
      props: {
        versions: [
          { id: 10, version_number: 1, status: "superseded", created_at: "2026-01-01T00:00:00Z", published_by: null },
        ],
      },
    });
    expect(wrapper.find('[data-testid="rollback-10"]').exists()).toBe(false);
  });

  it("hides the rollback button for a logged-in editor", async () => {
    const authStore = useAuthStore();
    authStore.roles = ["editor"];
    const wrapper = mount(VersionHistory, {
      props: {
        versions: [
          { id: 10, version_number: 1, status: "superseded", created_at: "2026-01-01T00:00:00Z", published_by: null },
        ],
      },
    });
    expect(wrapper.find('[data-testid="rollback-10"]').exists()).toBe(false);
  });

  it("emits rollback with the version id when a rollback button is clicked", async () => {
    const authStore = useAuthStore();
    authStore.roles = ["admin"];
    const wrapper = mount(VersionHistory, {
      props: {
        versions: [
          { id: 10, version_number: 1, status: "superseded", created_at: "2026-01-01", published_by: null },
          { id: 11, version_number: 2, status: "published", created_at: "2026-02-01", published_by: null },
        ],
      },
    });
    await wrapper.find('[data-testid="rollback-10"]').trigger("click");
    expect(wrapper.emitted("rollback")?.[0]).toEqual([10]);
  });
});
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd frontend && npm test -- VersionHistory.test.ts`
Expected: FAIL — `published_by` isn't rendered yet, and the rollback button currently shows for everyone regardless of role (no `canRollback` gate exists yet).

- [ ] **Step 3: Implement**

Replace `frontend/src/components/VersionHistory.vue` in full:

```vue
<script setup lang="ts">
import { computed } from "vue";
import { formatDateTime } from "../utils/dateFormat";
import { useAuthStore } from "../stores/auth";

interface VersionSummary {
  id: number;
  version_number: number;
  status: string;
  created_at: string;
  published_by: string | null;
}

defineProps<{ versions: VersionSummary[] }>();
const emit = defineEmits<{ (e: "rollback", versionId: number): void }>();

const authStore = useAuthStore();
const canRollback = computed(() => authStore.hasRole("reviewer") || authStore.hasRole("admin"));
</script>

<template>
  <ul class="flex flex-col gap-2">
    <li v-for="version in versions" :key="version.id" class="flex justify-between border-b py-2">
      <span>
        v{{ version.version_number }} — {{ version.status }} ({{ formatDateTime(version.created_at) }})<template
          v-if="version.published_by"
        > — published by {{ version.published_by }}</template>
      </span>
      <button
        v-if="version.status === 'superseded' && canRollback"
        :data-testid="`rollback-${version.id}`"
        type="button"
        class="text-blue-600 hover:underline"
        @click="emit('rollback', version.id)"
      >
        Roll back to this version
      </button>
    </li>
  </ul>
</template>
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd frontend && npm test -- VersionHistory.test.ts`
Expected: PASS (7 tests).

- [ ] **Step 5: Commit**

```bash
git add frontend/src/components/VersionHistory.vue frontend/src/components/__tests__/VersionHistory.test.ts
git commit -m "feat: show published-by and gate rollback by role in VersionHistory"
```

---

## Task 5: `PageView.vue` switches to the public version-history endpoint

**Files:**
- Modify: `frontend/src/views/PageView.vue`
- Test: `frontend/src/views/__tests__/PageView.test.ts`

**Interfaces:**
- Consumes: `usePagesStore().fetchPublicVersionHistory` (Task 3).
- Produces: `loadVersionHistory()` now calls `fetchPublicVersionHistory` instead of `fetchVersionHistory`. No other behavior change — `handleRollback` and the "Show version history" button are unaffected.

- [ ] **Step 1: Write the failing test**

Add to `frontend/src/views/__tests__/PageView.test.ts` (inside the existing `describe("PageView rating stars", ...)` block — the describe name predates this change and doesn't need renaming for this task):

```typescript
  it("loads version history from the public endpoint when Show version history is clicked", async () => {
    const { wrapper, pagesStore } = await setUpCurrentPage();
    const publicHistorySpy = vi.spyOn(pagesStore, "fetchPublicVersionHistory").mockResolvedValue([
      { id: 1, version_number: 1, status: "published", created_at: "2026-07-05T09:00:00Z", published_by: "reviewer@example.com" },
    ]);

    await wrapper.find("button").trigger("click");
    await wrapper.vm.$nextTick();

    expect(publicHistorySpy).toHaveBeenCalledWith(1);
  });
```

Note: `wrapper.find("button")` targets the first `<button>` in the rendered output. Check the brief's assumption holds by running Step 2 below — if multiple buttons exist and the first isn't "Show version history" (e.g. a rating star), use `wrapper.findAll("button")` and locate the one whose text is `"Show version history"` instead:
```typescript
  const buttons = wrapper.findAll("button");
  const showHistoryButton = buttons.find((b) => b.text() === "Show version history");
  await showHistoryButton!.trigger("click");
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd frontend && npm test -- PageView.test.ts`
Expected: FAIL — `pagesStore.fetchPublicVersionHistory` doesn't exist as a call target yet (current code calls `fetchVersionHistory`), so the spy is never invoked.

- [ ] **Step 3: Implement**

In `frontend/src/views/PageView.vue`, change:

```typescript
async function loadVersionHistory() {
  if (pagesStore.current?.page.id) {
    versions.value = await pagesStore.fetchVersionHistory(pagesStore.current.page.id);
  }
}
```

to:

```typescript
async function loadVersionHistory() {
  if (pagesStore.current?.page.id) {
    versions.value = await pagesStore.fetchPublicVersionHistory(pagesStore.current.page.id);
  }
}
```

No other changes to this file.

- [ ] **Step 4: Run test to verify it passes**

Run: `cd frontend && npm test -- PageView.test.ts`
Expected: PASS (2 tests: the pre-existing rating-star test plus the new one).

Then run the full frontend suite to check for regressions:

Run: `cd frontend && npm test`
Expected: all PASS.

- [ ] **Step 5: Commit**

```bash
git add frontend/src/views/PageView.vue frontend/src/views/__tests__/PageView.test.ts
git commit -m "feat: use the public version-history endpoint in PageView"
```

---

## Task 6: Full-suite verification and manual smoke test

**Files:** none (verification only)

**Interfaces:** none.

- [ ] **Step 1: Run the full backend test suite**

Run: `cd backend && poetry run pytest`
Expected: all tests pass, no regressions.

- [ ] **Step 2: Run the full frontend test suite**

Run: `cd frontend && npm test`
Expected: all tests pass.

- [ ] **Step 3: Manual smoke test**

Start both dev servers if not already running (check `lsof -i:5173,8000` first):
```bash
cd backend && poetry run uvicorn app.main:app --reload
```
```bash
cd frontend && npm run dev
```

1. As an anonymous visitor (logged out / private browsing), open a published page, click "Show version history". Verify the list loads without any login prompt, and each entry shows "published by `<email>`" (or nothing, for versions with no reviewer recorded).
2. Confirm no "Roll back to this version" button appears for the anonymous visitor.
3. Log in as an editor who owns that page. Reopen the page, click "Show version history" again. Confirm the rollback button still does NOT appear (editors, even the owner, are excluded now).
4. Log in as a reviewer or admin. Reopen the page, click "Show version history". Confirm the rollback button DOES appear next to any `superseded` entry, and clicking it successfully rolls back (page content updates, a new version-history entry order reflects the change).

- [ ] **Step 4: Report results**

No commit for this task — it's a verification checkpoint. If any step fails, open a new task to fix the regression before considering the plan complete.

---

## Self-Review Notes

- **Spec coverage:** Public `GET /pages/{id}/version-history` → Task 1. Rollback restricted to reviewer/admin → Task 2. `fetchPublicVersionHistory` store action → Task 3. `VersionHistory.vue` published-by + role gate → Task 4. `PageView.vue` switched to the new endpoint → Task 5. Manual verification (anonymous, owner-editor, reviewer/admin paths) → Task 6. All spec sections covered.
- **Placeholder scan:** no TBD/TODO; all steps have concrete code.
- **Type consistency:** `published_by: str | None` (backend, Task 1) matches `published_by: string | null` in the frontend `VersionSummary` (Task 4) and the store's return type (Task 3). `fetchPublicVersionHistory`'s name and signature are identical between Task 3 (defined) and Task 5 (consumed). The existing `fetchVersionHistory`/`GET /pages/{id}/versions` pairing is untouched throughout — confirmed no task modifies it.
