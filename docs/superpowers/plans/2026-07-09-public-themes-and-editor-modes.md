# Public Themes + Editor Modes Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add two selectable public interface themes (Klevu-style, SHI-style) with an admin switch, plus a parallel live preview and two-way markdown mode in the page editor.

**Architecture:** Backend gains a `site_settings` key-value table with public GET / admin PUT endpoints. Frontend `HomeView`/`PageView` become thin dispatchers over a theme registry (`classic` = current markup moved verbatim; `klevu` and `shi` are new component sets); `/preview/:theme` routes force a theme. The editor swaps its preview toggle for a side-by-side layout and gains a markdown textarea mode synced via `marked`/`turndown`.

**Tech Stack:** FastAPI + SQLModel (backend), Vue 3 + Pinia + Tailwind 4 + TipTap (frontend), `marked` + `turndown` (new deps), Vitest/pytest.

## Global Constraints

- The current public design must not change visually — its markup moves into `src/themes/classic/` verbatim.
- Valid theme values, everywhere: `classic`, `klevu`, `shi`. Default: `classic`.
- Only new npm deps allowed: `marked`, `turndown`, `@types/turndown`.
- Backend commands via Poetry from `backend/`; frontend via npm from `frontend/`.
- Commits end with `Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>`.

---

### Task 1: Backend — SiteSetting model + /settings/site endpoints

**Files:**
- Create: `backend/app/models/settings.py`
- Create: `backend/app/api/settings.py`
- Modify: `backend/app/main.py` (mount router)
- Test: `backend/tests/test_settings_api.py`

**Interfaces:**
- Consumes: `get_session` (app.db), `require_roles` (app.core.deps).
- Produces: `GET /settings/site` → `{"public_theme": str}` (public, default `"classic"`); `PUT /settings/site` body `{"public_theme": str}` (admin-only; 422 on invalid theme). Frontend Task 2 calls both.

- [ ] **Step 1: Write the failing tests**

Create `backend/tests/test_settings_api.py` (auth helper pattern copied from `tests/test_uploads_api.py`):
```python
from fastapi.testclient import TestClient
from sqlmodel import select

from app.main import app
from app.db import get_session
from app.models.user import User, Role, UserRole
from app.core.security import hash_password, create_access_token


def _client(session):
    app.dependency_overrides[get_session] = lambda: session
    return TestClient(app)


def _user_with_role(session, email, role_name):
    user = User(email=email, hashed_password=hash_password("pw"))
    session.add(user)
    session.commit()
    session.refresh(user)
    if role_name:
        role = session.exec(select(Role).where(Role.name == role_name)).first()
        if not role:
            role = Role(name=role_name)
            session.add(role)
            session.commit()
            session.refresh(role)
        session.add(UserRole(user_id=user.id, role_id=role.id))
        session.commit()
    return user


def test_get_site_settings_defaults_to_classic(session):
    client = _client(session)
    response = client.get("/settings/site")
    assert response.status_code == 200
    assert response.json() == {"public_theme": "classic"}
    app.dependency_overrides.clear()


def test_admin_can_update_theme_and_public_reads_it_back(session):
    admin = _user_with_role(session, "settings-admin@example.com", "admin")
    client = _client(session)
    response = client.put(
        "/settings/site",
        json={"public_theme": "klevu"},
        headers={"Authorization": f"Bearer {create_access_token(admin.id)}"},
    )
    assert response.status_code == 200
    assert client.get("/settings/site").json() == {"public_theme": "klevu"}
    app.dependency_overrides.clear()


def test_non_admin_cannot_update_theme(session):
    editor = _user_with_role(session, "settings-editor@example.com", "editor")
    client = _client(session)
    response = client.put(
        "/settings/site",
        json={"public_theme": "shi"},
        headers={"Authorization": f"Bearer {create_access_token(editor.id)}"},
    )
    assert response.status_code == 403
    app.dependency_overrides.clear()


def test_invalid_theme_rejected(session):
    admin = _user_with_role(session, "settings-admin2@example.com", "admin")
    client = _client(session)
    response = client.put(
        "/settings/site",
        json={"public_theme": "neon"},
        headers={"Authorization": f"Bearer {create_access_token(admin.id)}"},
    )
    assert response.status_code == 422
    app.dependency_overrides.clear()
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd backend && poetry run pytest tests/test_settings_api.py -v`
Expected: FAIL — 404s (router not mounted / model missing).

- [ ] **Step 3: Implement model, router, mounting**

Create `backend/app/models/settings.py`:
```python
from sqlmodel import SQLModel, Field


class SiteSetting(SQLModel, table=True):
    __tablename__ = "site_settings"
    key: str = Field(primary_key=True)
    value: str
```

Create `backend/app/api/settings.py`:
```python
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlmodel import Session

from app.core.deps import require_roles
from app.db import get_session
from app.models.settings import SiteSetting

router = APIRouter(prefix="/settings", tags=["settings"])

VALID_THEMES = {"classic", "klevu", "shi"}
THEME_KEY = "public_theme"


class SiteSettingsUpdate(BaseModel):
    public_theme: str


@router.get("/site")
def get_site_settings(session: Session = Depends(get_session)):
    setting = session.get(SiteSetting, THEME_KEY)
    return {"public_theme": setting.value if setting else "classic"}


@router.put("/site")
def update_site_settings(
    payload: SiteSettingsUpdate,
    session: Session = Depends(get_session),
    _: None = Depends(require_roles("admin")),
):
    if payload.public_theme not in VALID_THEMES:
        raise HTTPException(status_code=422, detail="Invalid theme")
    setting = session.get(SiteSetting, THEME_KEY)
    if setting:
        setting.value = payload.public_theme
    else:
        setting = SiteSetting(key=THEME_KEY, value=payload.public_theme)
    session.add(setting)
    session.commit()
    return {"public_theme": payload.public_theme}
```

In `backend/app/main.py` add:
```python
from app.api.settings import router as settings_router
```
and after the other `include_router` lines:
```python
app.include_router(settings_router)
```
Confirm the model is registered with `SQLModel.metadata` before `init_db()` runs: check how existing models are imported (e.g. `app/models/__init__.py` or imports inside `app/db.py`) and add `from app.models.settings import SiteSetting` in the same place the other models are imported.

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd backend && poetry run pytest tests/test_settings_api.py -v`
Expected: PASS (4 tests). Then run the full suite: `poetry run pytest` — expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/app/models/settings.py backend/app/api/settings.py backend/app/main.py backend/tests/test_settings_api.py
git commit -m "feat: add site settings model and /settings/site endpoints"
```

---

### Task 2: Frontend settings store + app-load fetch

**Files:**
- Create: `frontend/src/stores/settings.ts`
- Modify: `frontend/src/App.vue`
- Test: `frontend/src/stores/__tests__/settings.test.ts`

**Interfaces:**
- Consumes: `apiClient` (`src/api/client.ts`), Task 1 endpoints.
- Produces: `useSettingsStore()` with state `publicTheme: PublicTheme`, actions `fetchSiteSettings(): Promise<void>` and `updatePublicTheme(theme: PublicTheme): Promise<void>`; exported type `PublicTheme = "classic" | "klevu" | "shi"` and const `PUBLIC_THEMES`. Tasks 3 and 6 consume these exact names.

- [ ] **Step 1: Write the failing test**

Create `frontend/src/stores/__tests__/settings.test.ts`:
```ts
import { describe, it, expect, vi, beforeEach } from "vitest";
import { createPinia, setActivePinia } from "pinia";
import { useSettingsStore } from "../settings";
import { apiClient } from "../../api/client";

vi.mock("../../api/client", () => ({
  apiClient: { get: vi.fn(), put: vi.fn() },
}));

describe("settings store", () => {
  beforeEach(() => {
    setActivePinia(createPinia());
    vi.mocked(apiClient.get).mockReset();
    vi.mocked(apiClient.put).mockReset();
  });

  it("defaults to classic and loads the theme from the API", async () => {
    const store = useSettingsStore();
    expect(store.publicTheme).toBe("classic");
    vi.mocked(apiClient.get).mockResolvedValue({ data: { public_theme: "shi" } });
    await store.fetchSiteSettings();
    expect(store.publicTheme).toBe("shi");
  });

  it("falls back to classic when the fetch fails or returns junk", async () => {
    const store = useSettingsStore();
    vi.mocked(apiClient.get).mockRejectedValue(new Error("down"));
    await store.fetchSiteSettings();
    expect(store.publicTheme).toBe("classic");
    vi.mocked(apiClient.get).mockResolvedValue({ data: { public_theme: "neon" } });
    await store.fetchSiteSettings();
    expect(store.publicTheme).toBe("classic");
  });

  it("updates the theme via PUT", async () => {
    const store = useSettingsStore();
    vi.mocked(apiClient.put).mockResolvedValue({ data: { public_theme: "klevu" } });
    await store.updatePublicTheme("klevu");
    expect(apiClient.put).toHaveBeenCalledWith("/settings/site", { public_theme: "klevu" });
    expect(store.publicTheme).toBe("klevu");
  });
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd frontend && npx vitest run src/stores/__tests__/settings.test.ts`
Expected: FAIL — module `../settings` not found.

- [ ] **Step 3: Implement the store and App.vue hook**

Create `frontend/src/stores/settings.ts`:
```ts
import { defineStore } from "pinia";
import { apiClient } from "../api/client";

export type PublicTheme = "classic" | "klevu" | "shi";
export const PUBLIC_THEMES: PublicTheme[] = ["classic", "klevu", "shi"];

export const useSettingsStore = defineStore("settings", {
  state: () => ({ publicTheme: "classic" as PublicTheme }),
  actions: {
    async fetchSiteSettings() {
      try {
        const response = await apiClient.get("/settings/site");
        const theme = response.data.public_theme;
        this.publicTheme = PUBLIC_THEMES.includes(theme) ? theme : "classic";
      } catch {
        this.publicTheme = "classic";
      }
    },
    async updatePublicTheme(theme: PublicTheme) {
      await apiClient.put("/settings/site", { public_theme: theme });
      this.publicTheme = theme;
    },
  },
});
```

In `frontend/src/App.vue` replace the script block with:
```vue
<script setup lang="ts">
import { onMounted } from "vue";
import { useRoute } from "vue-router";
import NavBar from "./components/NavBar.vue";
import { useSettingsStore } from "./stores/settings";

const route = useRoute();
const settingsStore = useSettingsStore();
onMounted(() => settingsStore.fetchSiteSettings());
</script>
```

- [ ] **Step 4: Run tests**

Run: `npx vitest run src/stores/__tests__/settings.test.ts` — expected: PASS (3 tests). Then `npm test` — expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add frontend/src/stores/settings.ts frontend/src/stores/__tests__/settings.test.ts frontend/src/App.vue
git commit -m "feat: add settings store with public theme, fetch on app load"
```

---

### Task 3: Theme registry, classic extraction, dispatchers, preview routes

**Files:**
- Create: `frontend/src/themes/registry.ts`, `frontend/src/themes/useThemeLinks.ts`, `frontend/src/themes/usePublicPage.ts`, `frontend/src/themes/classic/ClassicHome.vue`, `frontend/src/themes/classic/ClassicPage.vue`
- Modify: `frontend/src/views/HomeView.vue`, `frontend/src/views/PageView.vue` (become dispatchers), `frontend/src/router/index.ts` (preview routes)
- Test: `frontend/src/themes/__tests__/registry.test.ts`

**Interfaces:**
- Consumes: `useSettingsStore` (Task 2).
- Produces: `themeRegistry: Record<string, { home: Component; page: Component }>` and `resolveTheme(name): { home; page }` (unknown/undefined → classic); `usePageLink(): (slug: string) => string` (returns `/preview/<theme>/pages/<slug>` when route has a `theme` param, else `/pages/<slug>`); `usePublicPage(): { pagesStore, breadcrumb, childPages, isCategory }`. Tasks 4–5 register their components in `themeRegistry` and consume the two composables.

- [ ] **Step 1: Write the failing test**

Create `frontend/src/themes/__tests__/registry.test.ts`:
```ts
import { describe, it, expect } from "vitest";
import { themeRegistry, resolveTheme } from "../registry";

describe("theme registry", () => {
  it("resolves classic by default and for unknown names", () => {
    expect(resolveTheme("classic")).toBe(themeRegistry.classic);
    expect(resolveTheme("nope")).toBe(themeRegistry.classic);
    expect(resolveTheme(undefined)).toBe(themeRegistry.classic);
  });
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `npx vitest run src/themes/__tests__/registry.test.ts`
Expected: FAIL — module not found.

- [ ] **Step 3: Move classic markup and build the registry**

Create `frontend/src/themes/classic/ClassicHome.vue`: move the ENTIRE current contents of `frontend/src/views/HomeView.vue` into it unchanged, except the import path fixes (`../stores/pages` → `../../stores/pages`, `../components/PublicHero.vue` → `../../components/PublicHero.vue`) and `defineOptions({ name: "ClassicHome" })`.

Create `frontend/src/themes/classic/ClassicPage.vue`: move the ENTIRE current contents of `frontend/src/views/PageView.vue` into it unchanged, with the same `../` → `../../` import-path fixes and `defineOptions({ name: "ClassicPage" })`.

Create `frontend/src/themes/registry.ts`:
```ts
import type { Component } from "vue";
import ClassicHome from "./classic/ClassicHome.vue";
import ClassicPage from "./classic/ClassicPage.vue";

export interface ThemeComponents {
  home: Component;
  page: Component;
}

export const themeRegistry: Record<string, ThemeComponents> = {
  classic: { home: ClassicHome, page: ClassicPage },
};

export function resolveTheme(name: string | null | undefined): ThemeComponents {
  return (name && themeRegistry[name]) || themeRegistry.classic;
}
```

Create `frontend/src/themes/useThemeLinks.ts`:
```ts
import { useRoute } from "vue-router";

export function usePageLink(): (slug: string) => string {
  const route = useRoute();
  return (slug: string) => {
    const theme = route.params.theme as string | undefined;
    return theme ? `/preview/${theme}/pages/${slug}` : `/pages/${slug}`;
  };
}
```

Create `frontend/src/themes/usePublicPage.ts` (shared page-data logic for the new themes; classic keeps its own copy untouched):
```ts
import { computed, onMounted, watch } from "vue";
import { useRoute } from "vue-router";
import { usePagesStore } from "../stores/pages";
import { buildBreadcrumb } from "../utils/breadcrumb";

export function usePublicPage() {
  const route = useRoute();
  const pagesStore = usePagesStore();

  function loadPage() {
    pagesStore.fetchBySlug(route.params.slug as string);
    if (pagesStore.tree.length === 0) {
      pagesStore.fetchTree();
    }
  }

  onMounted(loadPage);
  watch(() => route.params.slug, loadPage);

  const treeNode = computed(
    () => pagesStore.tree.find((p) => p.id === pagesStore.current?.page.id) ?? null,
  );
  const breadcrumb = computed(() =>
    treeNode.value ? buildBreadcrumb(pagesStore.tree, treeNode.value) : [],
  );
  const childPages = computed(() =>
    pagesStore.current ? pagesStore.tree.filter((p) => p.parent_id === pagesStore.current!.page.id) : [],
  );
  const isCategory = computed(() => childPages.value.length > 0);

  return { pagesStore, breadcrumb, childPages, isCategory };
}
```

Replace `frontend/src/views/HomeView.vue` entirely with:
```vue
<script setup lang="ts">
defineOptions({ name: "HomeView" });
import { computed } from "vue";
import { useRoute } from "vue-router";
import { useSettingsStore } from "../stores/settings";
import { resolveTheme } from "../themes/registry";

const route = useRoute();
const settingsStore = useSettingsStore();
const theme = computed(() => resolveTheme((route.params.theme as string) || settingsStore.publicTheme));
</script>

<template>
  <component :is="theme.home" />
</template>
```

Replace `frontend/src/views/PageView.vue` entirely with:
```vue
<script setup lang="ts">
defineOptions({ name: "PageView" });
import { computed } from "vue";
import { useRoute } from "vue-router";
import { useSettingsStore } from "../stores/settings";
import { resolveTheme } from "../themes/registry";

const route = useRoute();
const settingsStore = useSettingsStore();
const theme = computed(() => resolveTheme((route.params.theme as string) || settingsStore.publicTheme));
</script>

<template>
  <component :is="theme.page" />
</template>
```

In `frontend/src/router/index.ts` add to `routes` (after the `page-detail` route):
```ts
{
  path: "/preview/:theme",
  name: "preview-home",
  component: HomeView,
  meta: { public: true },
},
{
  path: "/preview/:theme/pages/:slug",
  name: "preview-page",
  component: () => import("../views/PageView.vue"),
  meta: { public: true },
},
```

- [ ] **Step 4: Run tests**

Run: `npx vitest run src/themes/__tests__/registry.test.ts` — expected: PASS.
Run: `npm test` — expected: PASS (existing HomeView/PageView-related tests must still pass; if any mount HomeView/PageView directly, they now render through the dispatcher — fix only import/mocking fallout, not assertions).

- [ ] **Step 5: Commit**

```bash
git add frontend/src/themes frontend/src/views/HomeView.vue frontend/src/views/PageView.vue frontend/src/router/index.ts
git commit -m "feat: theme registry with classic extraction, dispatchers, preview routes"
```

---

### Task 4: Klevu-style theme

**Files:**
- Create: `frontend/src/themes/klevu/KlevuHome.vue`, `frontend/src/themes/klevu/KlevuPage.vue`, `frontend/src/themes/klevu/KlevuHeader.vue`, `frontend/src/components/PageRating.vue`
- Modify: `frontend/src/themes/registry.ts` (register `klevu`)
- Test: `frontend/src/themes/__tests__/klevu.test.ts`

**Interfaces:**
- Consumes: `usePagesStore` (`categories` getter, `fetchTree`, `current`, `submitRating`), `usePageLink`, `usePublicPage` (Task 3).
- Produces: registry entry `klevu`; `PageRating.vue` with prop `slug: string` (reused by Task 5).

- [ ] **Step 1: Write the failing test**

Create `frontend/src/themes/__tests__/klevu.test.ts`:
```ts
import { describe, it, expect, vi, beforeEach } from "vitest";
import { mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { createRouter, createMemoryHistory } from "vue-router";
import KlevuHome from "../klevu/KlevuHome.vue";
import { usePagesStore } from "../../stores/pages";
import { themeRegistry } from "../registry";

function makeRouter() {
  return createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: "/", component: { template: "<div />" } },
      { path: "/search", component: { template: "<div />" } },
      { path: "/login", component: { template: "<div />" } },
      { path: "/pages/:slug", component: { template: "<div />" } },
    ],
  });
}

describe("klevu theme", () => {
  beforeEach(() => setActivePinia(createPinia()));

  it("is registered", () => {
    expect(themeRegistry.klevu).toBeDefined();
  });

  it("renders a card per top-level category", async () => {
    const router = makeRouter();
    const pagesStore = usePagesStore();
    vi.spyOn(pagesStore, "fetchTree").mockImplementation(async () => {
      pagesStore.tree = [
        { id: 1, slug: "guides", title: "Guides", parent_id: null },
        { id: 2, slug: "api", title: "API", parent_id: null },
        { id: 3, slug: "child", title: "Child", parent_id: 1 },
      ];
    });
    await router.push("/");
    await router.isReady();
    const wrapper = mount(KlevuHome, { global: { plugins: [router] } });
    await wrapper.vm.$nextTick();
    await wrapper.vm.$nextTick();
    expect(wrapper.findAll('[data-testid="klevu-category-card"]').length).toBe(2);
  });
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `npx vitest run src/themes/__tests__/klevu.test.ts`
Expected: FAIL — module not found.

- [ ] **Step 3: Implement the theme**

Create `frontend/src/components/PageRating.vue` (extracted copy of the classic rating block):
```vue
<script setup lang="ts">
import { ref } from "vue";
import { usePagesStore } from "../stores/pages";

const props = defineProps<{ slug: string }>();
const pagesStore = usePagesStore();
const submittedRating = ref<number | null>(null);

async function rate(score: number) {
  await pagesStore.submitRating(props.slug, score);
  submittedRating.value = score;
}
</script>

<template>
  <section class="mt-12 pt-8 border-t text-center">
    <p class="text-sm font-semibold text-gray-500 uppercase tracking-wide mb-4">Did this answer your question?</p>
    <div class="flex justify-center gap-2">
      <button
        v-for="n in 5"
        :key="n"
        type="button"
        :data-testid="`rating-star-${n}`"
        class="text-2xl"
        :class="submittedRating !== null && n <= submittedRating ? 'text-yellow-400' : 'text-gray-300'"
        @click="rate(n)"
      >
        ★
      </button>
    </div>
    <p v-if="submittedRating !== null" data-testid="rating-thanks" class="mt-2 text-sm text-gray-500">
      Thanks for your feedback!
    </p>
  </section>
</template>
```

Create `frontend/src/themes/klevu/KlevuHeader.vue`:
```vue
<script setup lang="ts">
import { useAuthStore } from "../../stores/auth";

const auth = useAuthStore();
</script>

<template>
  <header class="bg-slate-900 text-white">
    <div class="max-w-6xl mx-auto px-6 py-4 flex items-center gap-6">
      <router-link to="/" class="font-bold text-lg tracking-tight">Knowledge Base</router-link>
      <div class="flex-1"></div>
      <nav class="flex gap-5 text-sm text-slate-300">
        <router-link to="/search" class="hover:text-white">Search</router-link>
        <router-link v-if="!auth.isAuthenticated" to="/login" class="hover:text-white">Log in</router-link>
      </nav>
    </div>
  </header>
</template>
```

Create `frontend/src/themes/klevu/KlevuHome.vue`:
```vue
<script setup lang="ts">
import { onMounted } from "vue";
import { usePagesStore } from "../../stores/pages";
import { usePageLink } from "../useThemeLinks";
import KlevuHeader from "./KlevuHeader.vue";

const pagesStore = usePagesStore();
const pageLink = usePageLink();
onMounted(() => pagesStore.fetchTree());
</script>

<template>
  <div class="min-h-screen bg-white">
    <KlevuHeader />
    <section class="bg-slate-50 border-b">
      <div class="max-w-6xl mx-auto px-6 py-16 text-center">
        <h1 class="text-4xl font-bold mb-3">Build, Learn &amp; Get Support</h1>
        <p class="text-gray-600">Browse our documentation by topic.</p>
      </div>
    </section>
    <main class="max-w-6xl mx-auto px-6 py-12">
      <div class="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
        <router-link
          v-for="{ page, articleCount } in pagesStore.categories"
          :key="page.id"
          :to="pageLink(page.slug)"
          data-testid="klevu-category-card"
          class="block border rounded-xl p-6 hover:shadow-md hover:border-slate-400 transition"
        >
          <div class="w-10 h-10 rounded-lg bg-slate-900 text-white flex items-center justify-center font-bold mb-4">
            {{ page.title.charAt(0) }}
          </div>
          <h3 class="font-semibold text-lg mb-1">{{ page.title }}</h3>
          <p v-if="page.meta_description" class="text-sm text-gray-600 mb-3">{{ page.meta_description }}</p>
          <span class="text-sm font-medium text-blue-700">
            {{ articleCount === 1 ? "View 1 article →" : `View all articles (${articleCount}) →` }}
          </span>
        </router-link>
      </div>
    </main>
    <footer class="border-t py-6 text-center text-xs text-gray-500">© Knowledge Base. All rights reserved.</footer>
  </div>
</template>
```

Create `frontend/src/themes/klevu/KlevuPage.vue`:
```vue
<script setup lang="ts">
import { usePublicPage } from "../usePublicPage";
import { usePageLink } from "../useThemeLinks";
import PageRating from "../../components/PageRating.vue";
import KlevuHeader from "./KlevuHeader.vue";

const { pagesStore, breadcrumb, childPages, isCategory } = usePublicPage();
const pageLink = usePageLink();
</script>

<template>
  <div class="min-h-screen bg-white">
    <KlevuHeader />
    <main v-if="pagesStore.current" class="max-w-4xl mx-auto px-6 py-10">
      <nav class="text-sm text-gray-500 mb-6 flex flex-wrap gap-1">
        <router-link to="/" class="hover:underline">Home</router-link>
        <template v-for="crumb in breadcrumb" :key="crumb.id">
          <span>/</span>
          <router-link :to="pageLink(crumb.slug)" class="hover:underline">{{ crumb.title }}</router-link>
        </template>
      </nav>
      <h1 class="text-3xl font-bold mb-2">{{ pagesStore.current.page.title }}</h1>
      <p v-if="pagesStore.current.page.meta_description" class="text-gray-600 mb-8">
        {{ pagesStore.current.page.meta_description }}
      </p>
      <div v-if="isCategory" class="grid gap-4 sm:grid-cols-2">
        <router-link
          v-for="child in childPages"
          :key="child.id"
          :to="pageLink(child.slug)"
          class="block border rounded-xl p-5 hover:shadow-md hover:border-slate-400 transition"
        >
          <h3 class="font-semibold text-blue-700">{{ child.title }}</h3>
          <p v-if="child.meta_description" class="text-sm text-gray-600 mt-1">{{ child.meta_description }}</p>
        </router-link>
      </div>
      <template v-else>
        <div class="prose max-w-none" v-html="pagesStore.current.version.content_html"></div>
        <PageRating :slug="pagesStore.current.page.slug" />
      </template>
    </main>
  </div>
</template>
```

In `frontend/src/themes/registry.ts` add imports and the entry:
```ts
import KlevuHome from "./klevu/KlevuHome.vue";
import KlevuPage from "./klevu/KlevuPage.vue";
```
```ts
  klevu: { home: KlevuHome, page: KlevuPage },
```

- [ ] **Step 4: Run tests**

Run: `npx vitest run src/themes/__tests__/klevu.test.ts` — expected: PASS. Then `npm test` — expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add frontend/src/themes/klevu frontend/src/themes/registry.ts frontend/src/components/PageRating.vue frontend/src/themes/__tests__/klevu.test.ts
git commit -m "feat: add Klevu-style public theme"
```

---

### Task 5: SHI-style theme (sidebar layout)

**Files:**
- Create: `frontend/src/themes/shi/ShiLayout.vue`, `frontend/src/themes/shi/ShiHome.vue`, `frontend/src/themes/shi/ShiPage.vue`
- Modify: `frontend/src/themes/registry.ts` (register `shi`), `frontend/src/stores/pages.ts` (extend `PageVersionDetail` with dates)
- Test: `frontend/src/themes/__tests__/shi.test.ts`

**Interfaces:**
- Consumes: `usePagesStore`, `usePageLink`, `usePublicPage`, `PageRating` (Task 4), `formatDateTime` (`src/utils/dateFormat`).
- Produces: registry entry `shi`; `ShiLayout.vue` props `{ activePageId?: number | null }` with default slot; `PageVersionDetail` gains `created_at?: string; reviewed_at?: string | null`.

- [ ] **Step 1: Write the failing test**

Create `frontend/src/themes/__tests__/shi.test.ts`:
```ts
import { describe, it, expect, vi, beforeEach } from "vitest";
import { mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { createRouter, createMemoryHistory } from "vue-router";
import ShiLayout from "../shi/ShiLayout.vue";
import { usePagesStore } from "../../stores/pages";
import { themeRegistry } from "../registry";

function makeRouter() {
  return createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: "/", component: { template: "<div />" } },
      { path: "/search", component: { template: "<div />" } },
      { path: "/pages/:slug", component: { template: "<div />" } },
    ],
  });
}

const tree = [
  { id: 1, slug: "guides", title: "Guides", parent_id: null },
  { id: 2, slug: "install", title: "Install", parent_id: 1 },
  { id: 3, slug: "api", title: "API", parent_id: null },
];

async function mountLayout(activePageId: number | null = null) {
  const router = makeRouter();
  const pagesStore = usePagesStore();
  vi.spyOn(pagesStore, "fetchTree").mockImplementation(async () => {
    pagesStore.tree = tree as any;
  });
  await router.push("/");
  await router.isReady();
  const wrapper = mount(ShiLayout, {
    props: { activePageId },
    global: { plugins: [router] },
  });
  await wrapper.vm.$nextTick();
  await wrapper.vm.$nextTick();
  return wrapper;
}

describe("shi theme", () => {
  beforeEach(() => setActivePinia(createPinia()));

  it("is registered", () => {
    expect(themeRegistry.shi).toBeDefined();
  });

  it("renders top-level categories collapsed, expands on toggle", async () => {
    const wrapper = await mountLayout();
    expect(wrapper.find('[data-testid="shi-sidebar-link-2"]').exists()).toBe(false);
    await wrapper.find('[data-testid="shi-sidebar-toggle-1"]').trigger("click");
    expect(wrapper.find('[data-testid="shi-sidebar-link-2"]').exists()).toBe(true);
  });

  it("auto-expands the category containing the active page", async () => {
    const wrapper = await mountLayout(2);
    expect(wrapper.find('[data-testid="shi-sidebar-link-2"]').exists()).toBe(true);
  });
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `npx vitest run src/themes/__tests__/shi.test.ts`
Expected: FAIL — module not found.

- [ ] **Step 3: Implement the theme**

In `frontend/src/stores/pages.ts` extend the version interface:
```ts
export interface PageVersionDetail {
  content_html: string;
  created_at?: string;
  reviewed_at?: string | null;
}
```

Create `frontend/src/themes/shi/ShiLayout.vue`:
```vue
<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";
import { usePagesStore } from "../../stores/pages";
import { usePageLink } from "../useThemeLinks";
import { useAuthStore } from "../../stores/auth";

const props = defineProps<{ activePageId?: number | null }>();
const pagesStore = usePagesStore();
const auth = useAuthStore();
const pageLink = usePageLink();
const expanded = ref<Set<number>>(new Set());

onMounted(() => {
  if (pagesStore.tree.length === 0) {
    pagesStore.fetchTree();
  }
});

const categories = computed(() => pagesStore.tree.filter((p) => p.parent_id == null));
function childrenOf(id: number) {
  return pagesStore.tree.filter((p) => p.parent_id === id);
}

function toggle(id: number) {
  const next = new Set(expanded.value);
  next.has(id) ? next.delete(id) : next.add(id);
  expanded.value = next;
}

watch(
  [() => props.activePageId, () => pagesStore.tree],
  ([activeId]) => {
    if (activeId == null) return;
    const active = pagesStore.tree.find((p) => p.id === activeId);
    if (active?.parent_id != null) {
      expanded.value = new Set(expanded.value).add(active.parent_id);
    }
  },
  { immediate: true },
);
</script>

<template>
  <div class="min-h-screen bg-white flex flex-col">
    <header class="border-b px-6 py-3 flex items-center gap-6">
      <router-link to="/" class="font-bold">Knowledge Base</router-link>
      <div class="flex-1"></div>
      <router-link
        to="/search"
        class="text-sm text-gray-500 border rounded-md px-3 py-1.5 hover:border-gray-400"
      >
        Search docs…
      </router-link>
      <router-link v-if="!auth.isAuthenticated" to="/login" class="text-sm text-gray-500 hover:text-gray-900">
        Log in
      </router-link>
    </header>
    <div class="flex flex-1">
      <aside class="w-72 shrink-0 border-r px-4 py-6 text-sm hidden md:block">
        <nav class="flex flex-col gap-1">
          <div v-for="category in categories" :key="category.id">
            <div class="flex items-center">
              <router-link
                :to="pageLink(category.slug)"
                :data-testid="`shi-sidebar-category-${category.id}`"
                class="flex-1 px-2 py-1.5 rounded hover:bg-gray-100 font-medium"
                :class="{ 'bg-blue-50 text-blue-700': category.id === activePageId }"
              >
                {{ category.title }}
              </router-link>
              <button
                v-if="childrenOf(category.id).length"
                type="button"
                :data-testid="`shi-sidebar-toggle-${category.id}`"
                class="px-2 py-1 text-gray-400 hover:text-gray-700"
                @click="toggle(category.id)"
              >
                {{ expanded.has(category.id) ? "▾" : "▸" }}
              </button>
            </div>
            <div v-if="expanded.has(category.id)" class="ml-3 border-l pl-2 flex flex-col">
              <router-link
                v-for="child in childrenOf(category.id)"
                :key="child.id"
                :to="pageLink(child.slug)"
                :data-testid="`shi-sidebar-link-${child.id}`"
                class="px-2 py-1.5 rounded hover:bg-gray-100 text-gray-600"
                :class="{ 'bg-blue-50 text-blue-700': child.id === activePageId }"
              >
                {{ child.title }}
              </router-link>
            </div>
          </div>
        </nav>
      </aside>
      <main class="flex-1 min-w-0 px-8 py-10 max-w-3xl">
        <slot />
      </main>
    </div>
  </div>
</template>
```

Create `frontend/src/themes/shi/ShiHome.vue`:
```vue
<script setup lang="ts">
import { usePagesStore } from "../../stores/pages";
import { usePageLink } from "../useThemeLinks";
import ShiLayout from "./ShiLayout.vue";

const pagesStore = usePagesStore();
const pageLink = usePageLink();
</script>

<template>
  <ShiLayout>
    <h1 class="text-3xl font-bold mb-3">Welcome 👋</h1>
    <p class="text-gray-600 mb-8">Use the sidebar to browse the documentation, or jump into a topic below.</p>
    <div class="flex flex-col gap-3">
      <router-link
        v-for="{ page, articleCount } in pagesStore.categories"
        :key="page.id"
        :to="pageLink(page.slug)"
        data-testid="shi-home-category"
        class="block border rounded-lg p-4 hover:border-blue-600 hover:shadow-sm transition"
      >
        <h3 class="font-semibold text-blue-700">{{ page.title }}</h3>
        <p v-if="page.meta_description" class="text-sm text-gray-600 mt-1">{{ page.meta_description }}</p>
        <span class="text-xs text-gray-500">{{ articleCount }} article(s)</span>
      </router-link>
    </div>
  </ShiLayout>
</template>
```

Create `frontend/src/themes/shi/ShiPage.vue`:
```vue
<script setup lang="ts">
import { computed } from "vue";
import { usePublicPage } from "../usePublicPage";
import { usePageLink } from "../useThemeLinks";
import { formatDateTime } from "../../utils/dateFormat";
import PageRating from "../../components/PageRating.vue";
import ShiLayout from "./ShiLayout.vue";

const { pagesStore, childPages, isCategory } = usePublicPage();
const pageLink = usePageLink();

const updatedAt = computed(() => {
  const version = pagesStore.current?.version;
  const stamp = version?.reviewed_at || version?.created_at;
  return stamp ? formatDateTime(stamp) : null;
});

const siblings = computed(() => {
  const current = pagesStore.current;
  if (!current) return [];
  const me = pagesStore.tree.find((p) => p.id === current.page.id);
  if (!me) return [];
  return pagesStore.tree.filter((p) => p.parent_id === me.parent_id);
});
const myIndex = computed(() => siblings.value.findIndex((p) => p.id === pagesStore.current?.page.id));
const prevPage = computed(() => (myIndex.value > 0 ? siblings.value[myIndex.value - 1] : null));
const nextPage = computed(() =>
  myIndex.value >= 0 && myIndex.value < siblings.value.length - 1 ? siblings.value[myIndex.value + 1] : null,
);
</script>

<template>
  <ShiLayout :active-page-id="pagesStore.current?.page.id ?? null">
    <template v-if="pagesStore.current">
      <h1 class="text-3xl font-bold mb-2">{{ pagesStore.current.page.title }}</h1>
      <p v-if="updatedAt" data-testid="shi-updated-at" class="text-xs text-gray-400 mb-8">Updated {{ updatedAt }}</p>
      <div v-if="isCategory" class="flex flex-col gap-3">
        <router-link
          v-for="child in childPages"
          :key="child.id"
          :to="pageLink(child.slug)"
          class="block border rounded-lg p-4 hover:border-blue-600 hover:shadow-sm transition"
        >
          <h3 class="font-semibold text-blue-700">{{ child.title }}</h3>
          <p v-if="child.meta_description" class="text-sm text-gray-600 mt-1">{{ child.meta_description }}</p>
        </router-link>
      </div>
      <template v-else>
        <div class="prose max-w-none" v-html="pagesStore.current.version.content_html"></div>
        <PageRating :slug="pagesStore.current.page.slug" />
        <nav class="mt-10 pt-6 border-t flex justify-between text-sm">
          <router-link v-if="prevPage" :to="pageLink(prevPage.slug)" data-testid="shi-prev" class="text-blue-700 hover:underline">
            ← {{ prevPage.title }}
          </router-link>
          <span v-else></span>
          <router-link v-if="nextPage" :to="pageLink(nextPage.slug)" data-testid="shi-next" class="text-blue-700 hover:underline">
            {{ nextPage.title }} →
          </router-link>
        </nav>
      </template>
    </template>
  </ShiLayout>
</template>
```

In `frontend/src/themes/registry.ts` add imports and the entry:
```ts
import ShiHome from "./shi/ShiHome.vue";
import ShiPage from "./shi/ShiPage.vue";
```
```ts
  shi: { home: ShiHome, page: ShiPage },
```

- [ ] **Step 4: Run tests**

Run: `npx vitest run src/themes/__tests__/shi.test.ts` — expected: PASS. Then `npm test` — expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add frontend/src/themes/shi frontend/src/themes/registry.ts frontend/src/stores/pages.ts frontend/src/themes/__tests__/shi.test.ts
git commit -m "feat: add SHI-style sidebar public theme"
```

---

### Task 6: Admin settings page + nav link

**Files:**
- Create: `frontend/src/views/AdminSettingsView.vue`
- Modify: `frontend/src/router/index.ts` (route), `frontend/src/components/NavBar.vue` (admin link)
- Test: `frontend/src/views/__tests__/AdminSettingsView.test.ts`

**Interfaces:**
- Consumes: `useSettingsStore` (`publicTheme`, `fetchSiteSettings`, `updatePublicTheme`), `PUBLIC_THEMES` (Task 2).
- Produces: route `/admin/settings` (`requiresRole: "admin"`); testids `admin-theme-<theme>` (radio), `admin-theme-save`, `admin-theme-saved-message`.

- [ ] **Step 1: Write the failing test**

Create `frontend/src/views/__tests__/AdminSettingsView.test.ts`:
```ts
import { describe, it, expect, vi, beforeEach } from "vitest";
import { mount, flushPromises } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import AdminSettingsView from "../AdminSettingsView.vue";
import { useSettingsStore } from "../../stores/settings";

describe("AdminSettingsView", () => {
  beforeEach(() => setActivePinia(createPinia()));

  it("saves the selected theme", async () => {
    const settingsStore = useSettingsStore();
    vi.spyOn(settingsStore, "fetchSiteSettings").mockResolvedValue();
    const updateSpy = vi.spyOn(settingsStore, "updatePublicTheme").mockResolvedValue();

    const wrapper = mount(AdminSettingsView);
    await flushPromises();
    await wrapper.find('[data-testid="admin-theme-shi"]').setValue(true);
    await wrapper.find('[data-testid="admin-theme-save"]').trigger("click");
    await flushPromises();

    expect(updateSpy).toHaveBeenCalledWith("shi");
    expect(wrapper.find('[data-testid="admin-theme-saved-message"]').exists()).toBe(true);
  });
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `npx vitest run src/views/__tests__/AdminSettingsView.test.ts`
Expected: FAIL — module not found.

- [ ] **Step 3: Implement the view, route, nav link**

Create `frontend/src/views/AdminSettingsView.vue`:
```vue
<script setup lang="ts">
defineOptions({ name: "AdminSettingsView" });
import { onMounted, ref } from "vue";
import { useSettingsStore, type PublicTheme } from "../stores/settings";

const settingsStore = useSettingsStore();
const selected = ref<PublicTheme>("classic");
const saved = ref(false);
const error = ref("");

const themeOptions: { value: PublicTheme; label: string; description: string }[] = [
  { value: "classic", label: "Current", description: "The existing hero + category card design." },
  { value: "klevu", label: "Klevu-style", description: "Dark top nav, large hero, icon card grid." },
  { value: "shi", label: "SHI-style", description: "Left sidebar navigation with expandable categories." },
];

onMounted(async () => {
  await settingsStore.fetchSiteSettings();
  selected.value = settingsStore.publicTheme;
});

async function save() {
  saved.value = false;
  error.value = "";
  try {
    await settingsStore.updatePublicTheme(selected.value);
    saved.value = true;
  } catch {
    error.value = "Failed to save the theme.";
  }
}
</script>

<template>
  <main class="p-8 max-w-3xl mx-auto flex flex-col gap-4">
    <h1 class="text-2xl font-bold">Site Settings</h1>
    <h2 class="text-lg font-semibold">Public interface</h2>
    <p class="text-sm text-gray-600">Choose which design public visitors see.</p>
    <label
      v-for="option in themeOptions"
      :key="option.value"
      class="flex items-start gap-3 border rounded-lg p-4 cursor-pointer"
      :class="{ 'border-blue-600 bg-blue-50': selected === option.value }"
    >
      <input
        type="radio"
        name="public-theme"
        :value="option.value"
        v-model="selected"
        :data-testid="`admin-theme-${option.value}`"
        class="mt-1"
      />
      <span class="flex-1">
        <span class="font-semibold block">{{ option.label }}</span>
        <span class="text-sm text-gray-600 block">{{ option.description }}</span>
      </span>
      <a
        :href="`/preview/${option.value}`"
        target="_blank"
        rel="noopener"
        class="text-sm text-blue-600 hover:underline"
        @click.stop
      >
        Preview ↗
      </a>
    </label>
    <p v-if="error" class="text-red-700">{{ error }}</p>
    <p v-if="saved" data-testid="admin-theme-saved-message" class="text-green-700">Theme saved.</p>
    <div>
      <button type="button" data-testid="admin-theme-save" class="bg-blue-600 text-white rounded px-4 py-2" @click="save">
        Save
      </button>
    </div>
  </main>
</template>
```

In `frontend/src/router/index.ts` add after the `admin-failed-searches` route:
```ts
{
  path: "/admin/settings",
  name: "admin-settings",
  component: () => import("../views/AdminSettingsView.vue"),
  meta: { requiresRole: "admin" },
},
```

In `frontend/src/components/NavBar.vue` add inside the admin `<template v-if="auth.hasRole('admin')">` block:
```html
<router-link data-testid="nav-admin-settings" to="/admin/settings">Settings</router-link>
```

- [ ] **Step 4: Run tests**

Run: `npx vitest run src/views/__tests__/AdminSettingsView.test.ts` — expected: PASS. Then `npm test` — expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add frontend/src/views/AdminSettingsView.vue frontend/src/views/__tests__/AdminSettingsView.test.ts frontend/src/router/index.ts frontend/src/components/NavBar.vue
git commit -m "feat: admin settings page with public theme switch"
```

---

### Task 7: Parallel side-by-side editor preview

**Files:**
- Modify: `frontend/src/views/EditPageView.vue`, `frontend/src/views/AddPageView.vue`
- Test: `frontend/src/views/__tests__/EditPageView.test.ts`, `frontend/src/views/__tests__/AddPageView.test.ts`

**Interfaces:**
- Consumes: `RichTextEditor` v-model (unchanged).
- Produces: `edit-page-preview` / `add-page-preview` panes rendered permanently beside the editor; the `*-preview-toggle` buttons and `showPreview` refs are REMOVED.

- [ ] **Step 1: Update the tests (preview always visible)**

In `frontend/src/views/__tests__/EditPageView.test.ts`:
- Delete the test `"hides the preview until the toggle is clicked"`.
- Remove both `await wrapper.find('[data-testid="edit-page-preview-toggle"]').trigger("click");` lines (in `"loads all existing fields..."` and `"creates a new draft from published content..."`) — the preview assertions stay.

In `frontend/src/views/__tests__/AddPageView.test.ts`:
- Delete the test `"hides the preview until the toggle is clicked"`.
- In `"shows a preview pane that mirrors the editor content when toggled"`, rename it to `"shows a live preview pane that mirrors the editor content"` and replace the toggle-click line with `await wrapper.vm.$nextTick();`.

- [ ] **Step 2: Run tests to verify they fail**

Run: `npx vitest run src/views/__tests__/EditPageView.test.ts src/views/__tests__/AddPageView.test.ts`
Expected: FAIL — preview not rendered without toggle.

- [ ] **Step 3: Update both views**

In `frontend/src/views/EditPageView.vue`: delete `const showPreview = ref(false);` and replace the content block:
```html
<div class="flex items-center justify-between">
  <h2 class="text-lg font-semibold">Content</h2>
  <button ... data-testid="edit-page-preview-toggle" ... >...</button>
</div>
<RichTextEditor v-show="!showPreview" v-model="content" />
<div v-if="showPreview" data-testid="edit-page-preview" ... v-html="content"></div>
```
with:
```html
<h2 class="text-lg font-semibold">Content</h2>
<div class="grid gap-4 lg:grid-cols-2 items-start">
  <RichTextEditor v-model="content" />
  <div
    data-testid="edit-page-preview"
    class="prose max-w-none border rounded-lg p-4 min-h-[500px] max-h-[75vh] overflow-auto"
    v-html="content"
  ></div>
</div>
```

Apply the identical change in `frontend/src/views/AddPageView.vue` (testid `add-page-preview`, delete its `showPreview` ref and toggle button).

- [ ] **Step 4: Run tests**

Run: `npm test` — expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add frontend/src/views/EditPageView.vue frontend/src/views/AddPageView.vue frontend/src/views/__tests__/EditPageView.test.ts frontend/src/views/__tests__/AddPageView.test.ts
git commit -m "feat: parallel side-by-side live preview in page editor"
```

---

### Task 8: Markdown mode in RichTextEditor

**Files:**
- Modify: `frontend/package.json` (add `marked`, `turndown`, `@types/turndown`), `frontend/src/components/RichTextEditor.vue`
- Test: `frontend/src/components/__tests__/RichTextEditor.test.ts`

**Interfaces:**
- Consumes: existing `RichTextEditor` v-model contract (unchanged for parents).
- Produces: testids `editor-mode-rich`, `editor-mode-markdown`, `editor-markdown-textarea`, `editor-markdown-error`. Markdown edits emit `update:modelValue` with converted HTML (debounced 300 ms).

- [ ] **Step 1: Install dependencies**

Run: `cd frontend && npm install marked turndown && npm install -D @types/turndown`

- [ ] **Step 2: Add failing tests**

Append to the `describe` block in `frontend/src/components/__tests__/RichTextEditor.test.ts`:
```ts
it("shows the markdown equivalent when switching to markdown mode", async () => {
  const wrapper = mount(RichTextEditor, { props: { modelValue: "<h1>Title</h1><p><strong>bold</strong></p>" } });
  await wrapper.vm.$nextTick();
  await wrapper.find('[data-testid="editor-mode-markdown"]').trigger("click");
  const textarea = wrapper.find('[data-testid="editor-markdown-textarea"]');
  expect(textarea.exists()).toBe(true);
  expect((textarea.element as HTMLTextAreaElement).value).toContain("# Title");
  expect((textarea.element as HTMLTextAreaElement).value).toContain("**bold**");
});

it("emits converted HTML when markdown is edited", async () => {
  vi.useFakeTimers();
  const wrapper = mount(RichTextEditor, { props: { modelValue: "<p>hi</p>" } });
  await wrapper.vm.$nextTick();
  await wrapper.find('[data-testid="editor-mode-markdown"]').trigger("click");
  await wrapper.find('[data-testid="editor-markdown-textarea"]').setValue("# Hello");
  vi.advanceTimersByTime(400);
  await wrapper.vm.$nextTick();
  const emissions = wrapper.emitted("update:modelValue")!;
  expect(String(emissions[emissions.length - 1][0])).toContain("<h1>Hello</h1>");
  vi.useRealTimers();
});
```

- [ ] **Step 3: Run tests to verify they fail**

Run: `npx vitest run src/components/__tests__/RichTextEditor.test.ts`
Expected: FAIL — `editor-mode-markdown` not found.

- [ ] **Step 4: Implement markdown mode**

In `frontend/src/components/RichTextEditor.vue` script section, add imports:
```ts
import { marked } from "marked";
import TurndownService from "turndown";
```
and after the `uploadError` ref:
```ts
const mode = ref<"rich" | "markdown">("rich");
const markdownText = ref("");
const markdownError = ref("");
let markdownTimer: ReturnType<typeof setTimeout> | undefined;

const turndown = new TurndownService({ headingStyle: "atx", codeBlockStyle: "fenced" });
turndown.keep(["iframe", "table", "img"]);

function applyMarkdown() {
  try {
    const html = marked.parse(markdownText.value, { async: false }) as string;
    markdownError.value = "";
    emit("update:modelValue", html);
  } catch {
    markdownError.value = "Could not convert markdown — last valid content kept.";
  }
}

function onMarkdownInput() {
  clearTimeout(markdownTimer);
  markdownTimer = setTimeout(applyMarkdown, 300);
}

function switchMode(next: "rich" | "markdown") {
  if (next === mode.value) return;
  if (next === "markdown") {
    markdownText.value = turndown.turndown(editor.value?.getHTML() ?? props.modelValue);
  } else {
    clearTimeout(markdownTimer);
    applyMarkdown();
    const html = marked.parse(markdownText.value, { async: false }) as string;
    editor.value?.commands.setContent(html, false);
  }
  mode.value = next;
}
```

In the template:
- Add a mode-switch bar as the FIRST child inside the root `<div class="border rounded-lg bg-white">`:
```html
<div class="flex items-center gap-1 border-b p-2 bg-gray-50 rounded-t-lg text-sm">
  <button
    type="button"
    data-testid="editor-mode-rich"
    :class="btnClass(mode === 'rich')"
    @click="switchMode('rich')"
  >
    Rich text
  </button>
  <button
    type="button"
    data-testid="editor-mode-markdown"
    :class="btnClass(mode === 'markdown')"
    @click="switchMode('markdown')"
  >
    Markdown
  </button>
</div>
```
- Change the toolbar row's `v-if="editor"` to `v-if="editor && mode === 'rich'"`, and the table-controls row's `v-if="editor?.isActive('table')"` to `v-if="mode === 'rich' && editor?.isActive('table')"`. Remove `rounded-t-lg` from the toolbar row (the mode bar is now the top).
- Wrap the editor surface and add the textarea at the end (replace the bare `<editor-content …/>` line):
```html
<editor-content v-show="mode === 'rich'" :editor="editor" class="max-h-[75vh] overflow-y-auto" />
<p v-if="markdownError" data-testid="editor-markdown-error" class="text-red-700 text-sm px-4 pt-2">
  {{ markdownError }}
</p>
<textarea
  v-if="mode === 'markdown'"
  data-testid="editor-markdown-textarea"
  v-model="markdownText"
  class="w-full font-mono text-sm p-4 min-h-[500px] max-h-[75vh] focus:outline-none resize-y"
  @input="onMarkdownInput"
></textarea>
```

- [ ] **Step 5: Run tests**

Run: `npx vitest run src/components/__tests__/RichTextEditor.test.ts` — expected: PASS (5 tests). Then `npm test` — expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add frontend/package.json frontend/package-lock.json frontend/src/components/RichTextEditor.vue frontend/src/components/__tests__/RichTextEditor.test.ts
git commit -m "feat: two-way markdown mode in rich text editor"
```

---

### Task 9: Manual end-to-end verification

**Files:** none.

- [ ] **Step 1: Verify in the browser** (backend `poetry run uvicorn app.main:app --reload`, frontend `npm run dev`)

1. `/preview/klevu` and `/preview/shi` render the new designs; links inside them stay within the preview; `/` still shows the current design.
2. `/admin/settings` (as admin): pick Klevu-style, Save → open `/` in a fresh tab → Klevu design shows. Switch back to Current → `/` shows the original design.
3. SHI preview: sidebar categories expand/collapse; opening an article auto-expands its category and highlights it; Previous/Next links navigate siblings; "Updated <date>" shows.
4. Edit a page: editor and preview side by side, preview updates while typing.
5. Switch to Markdown mode: markdown shows; type `# Hello` → preview shows the heading; switch back to Rich text → heading present in WYSIWYG; save draft round-trips.
