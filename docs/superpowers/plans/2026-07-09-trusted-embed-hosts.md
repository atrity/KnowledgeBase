# Trusted Embed Hosts Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Admins can add trusted iframe embed hosts (e.g. scribehow.com) in the admin portal; the sanitizer honors them and the editor embeds matching URLs as iframes.

**Architecture:** `sanitize_html` gains an `extra_iframe_hosts` parameter threaded through `_IframeFilter` (its hardened logic untouched). Hosts persist in `site_settings` under `trusted_iframe_hosts` (JSON array) via the existing settings endpoints, now field-optional. The admin settings page gets a host-management section; the editor's embed dispatch inserts a generic iframe node for trusted hosts.

**Tech Stack:** FastAPI + stdlib HTMLParser + nh3, Vue 3 + Pinia + TipTap, pytest/Vitest.

## Global Constraints

- `_IframeFilter` parsing/suppression logic MUST NOT change — only how the trusted-host list is supplied.
- YouTube and Vimeo remain built-in and non-removable.
- Hostname validation regex (backend): `^(?!-)[A-Za-z0-9-]{1,63}(?<!-)(\.[A-Za-z0-9-]{1,63})+$`.
- No new dependencies.
- Commits end with `Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>`.

---

### Task 1: sanitize_html accepts extra iframe hosts

**Files:**
- Modify: `backend/app/services/sanitize.py`
- Test: `backend/tests/test_sanitize.py`

**Interfaces:**
- Produces: `sanitize_html(raw_html: str, extra_iframe_hosts: Iterable[str] = ()) -> str`; extras use the same exact-or-subdomain match as built-ins. Task 2 passes DB-loaded hosts here.

- [ ] **Step 1: Write the failing tests**

Append to `backend/tests/test_sanitize.py`:
```python
def test_extra_iframe_host_is_trusted_when_passed():
    html = '<iframe src="https://scribehow.com/embed-preview/abc?as=video"></iframe>'
    assert "scribehow.com" in sanitize_html(html, extra_iframe_hosts=["scribehow.com"])
    assert "scribehow.com" not in sanitize_html(html)


def test_extra_iframe_host_subdomain_matches():
    html = '<iframe src="https://app.scribehow.com/embed/abc"></iframe>'
    assert "app.scribehow.com" in sanitize_html(html, extra_iframe_hosts=["scribehow.com"])


def test_builtin_hosts_still_trusted_alongside_extras():
    html = '<iframe src="https://www.youtube.com/embed/xyz"></iframe><iframe src="https://evil.example.com/x"></iframe>'
    result = sanitize_html(html, extra_iframe_hosts=["scribehow.com"])
    assert "youtube.com" in result
    assert "evil.example.com" not in result
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd backend && poetry run pytest tests/test_sanitize.py -v -k extra`
Expected: FAIL — `sanitize_html() got an unexpected keyword argument`.

- [ ] **Step 3: Thread the parameter through**

In `backend/app/services/sanitize.py`:

Add `from collections.abc import Iterable` to the imports.

Change `_is_trusted_iframe_host` to:
```python
def _is_trusted_iframe_host(hostname: str | None, extra_hosts: tuple[str, ...] = ()) -> bool:
    if not hostname:
        return False
    hostname = hostname.lower()
    return any(
        hostname == trusted or hostname.endswith("." + trusted)
        for trusted in (*_TRUSTED_IFRAME_HOSTS, *extra_hosts)
    )
```

In `_IframeFilter.__init__`, accept and store extras:
```python
    def __init__(self, extra_hosts: Iterable[str] = ()) -> None:
        super().__init__(convert_charrefs=False)
        self._extra_hosts = tuple(h.lower() for h in extra_hosts)
```
(keep the existing `self._out` / `self._iframe_stack` lines).

In `_iframe_is_trusted`, change the final line to:
```python
        return _is_trusted_iframe_host(hostname, self._extra_hosts)
```

Change `_clean_iframe_src` and `sanitize_html` to:
```python
def _clean_iframe_src(html: str, extra_hosts: Iterable[str] = ()) -> str:
    parser = _IframeFilter(extra_hosts)
    parser.feed(html)
    parser.close()
    return parser.get_output()


def sanitize_html(raw_html: str, extra_iframe_hosts: Iterable[str] = ()) -> str:
    pre_cleaned = _clean_iframe_src(raw_html, extra_iframe_hosts)
    return nh3.clean(
        pre_cleaned,
        tags=_ALLOWED_TAGS,
        attributes=_ALLOWED_ATTRIBUTES,
        link_rel=None,
    )
```

- [ ] **Step 4: Run the sanitize suite**

Run: `cd backend && poetry run pytest tests/test_sanitize.py -v`
Expected: PASS (all 17).

- [ ] **Step 5: Commit**

```bash
git add backend/app/services/sanitize.py backend/tests/test_sanitize.py
git commit -m "feat: sanitize_html accepts extra trusted iframe hosts"
```

---

### Task 2: Settings API stores hosts; page-save endpoints use them

**Files:**
- Modify: `backend/app/api/settings.py`, `backend/app/api/pages.py`, `backend/app/api/review.py`
- Test: `backend/tests/test_settings_api.py`

**Interfaces:**
- Consumes: `sanitize_html(..., extra_iframe_hosts=...)` (Task 1).
- Produces: `GET /settings/site` → `{"public_theme": str, "trusted_iframe_hosts": list[str]}`; `PUT /settings/site` with optional fields; helper `get_trusted_iframe_hosts(session) -> list[str]` exported from `app.api.settings` for the page/review endpoints and any future sanitize caller.

- [ ] **Step 1: Write the failing tests**

Append to `backend/tests/test_settings_api.py`:
```python
def test_get_settings_includes_empty_hosts_by_default(session):
    client = _client(session)
    body = client.get("/settings/site").json()
    assert body["trusted_iframe_hosts"] == []
    app.dependency_overrides.clear()


def test_admin_can_add_trusted_hosts_and_they_round_trip(session):
    admin = _user_with_role(session, "hosts-admin@example.com", "admin")
    client = _client(session)
    response = client.put(
        "/settings/site",
        json={"trusted_iframe_hosts": ["ScribeHow.com", "scribehow.com", "loom.com"]},
        headers={"Authorization": f"Bearer {create_access_token(admin.id)}"},
    )
    assert response.status_code == 200
    body = client.get("/settings/site").json()
    assert body["trusted_iframe_hosts"] == ["scribehow.com", "loom.com"]
    app.dependency_overrides.clear()


def test_invalid_hostname_rejected(session):
    admin = _user_with_role(session, "hosts-admin2@example.com", "admin")
    client = _client(session)
    response = client.put(
        "/settings/site",
        json={"trusted_iframe_hosts": ["https://scribehow.com/x"]},
        headers={"Authorization": f"Bearer {create_access_token(admin.id)}"},
    )
    assert response.status_code == 422
    assert "Invalid hostname" in response.json()["detail"]
    app.dependency_overrides.clear()


def test_theme_only_update_leaves_hosts_untouched(session):
    admin = _user_with_role(session, "hosts-admin3@example.com", "admin")
    client = _client(session)
    headers = {"Authorization": f"Bearer {create_access_token(admin.id)}"}
    client.put("/settings/site", json={"trusted_iframe_hosts": ["scribehow.com"]}, headers=headers)
    client.put("/settings/site", json={"public_theme": "klevu"}, headers=headers)
    body = client.get("/settings/site").json()
    assert body["public_theme"] == "klevu"
    assert body["trusted_iframe_hosts"] == ["scribehow.com"]
    app.dependency_overrides.clear()
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd backend && poetry run pytest tests/test_settings_api.py -v`
Expected: new tests FAIL (`trusted_iframe_hosts` missing / PUT requires public_theme).

- [ ] **Step 3: Implement the settings changes**

Replace the body of `backend/app/api/settings.py` below the router declaration with:
```python
VALID_THEMES = {"classic", "klevu", "shi"}
THEME_KEY = "public_theme"
HOSTS_KEY = "trusted_iframe_hosts"
_HOSTNAME_RE = re.compile(r"^(?!-)[A-Za-z0-9-]{1,63}(?<!-)(\.[A-Za-z0-9-]{1,63})+$")


class SiteSettingsUpdate(BaseModel):
    public_theme: str | None = None
    trusted_iframe_hosts: list[str] | None = None


def get_trusted_iframe_hosts(session: Session) -> list[str]:
    setting = session.get(SiteSetting, HOSTS_KEY)
    return json.loads(setting.value) if setting else []


def _current_settings(session: Session) -> dict:
    theme = session.get(SiteSetting, THEME_KEY)
    return {
        "public_theme": theme.value if theme else "classic",
        "trusted_iframe_hosts": get_trusted_iframe_hosts(session),
    }


def _upsert(session: Session, key: str, value: str) -> None:
    setting = session.get(SiteSetting, key)
    if setting:
        setting.value = value
    else:
        setting = SiteSetting(key=key, value=value)
    session.add(setting)


@router.get("/site")
def get_site_settings(session: Session = Depends(get_session)):
    return _current_settings(session)


@router.put("/site")
def update_site_settings(
    payload: SiteSettingsUpdate,
    session: Session = Depends(get_session),
    _: None = Depends(require_roles("admin")),
):
    if payload.public_theme is not None:
        if payload.public_theme not in VALID_THEMES:
            raise HTTPException(status_code=422, detail="Invalid theme")
        _upsert(session, THEME_KEY, payload.public_theme)
    if payload.trusted_iframe_hosts is not None:
        normalized = []
        for host in payload.trusted_iframe_hosts:
            host = host.strip().lower()
            if not _HOSTNAME_RE.match(host):
                raise HTTPException(status_code=422, detail=f"Invalid hostname: {host}")
            if host not in normalized:
                normalized.append(host)
        _upsert(session, HOSTS_KEY, json.dumps(normalized))
    session.commit()
    return _current_settings(session)
```
Add `import json` and `import re` to the imports.

- [ ] **Step 4: Wire the sanitize callers**

In `backend/app/api/pages.py`: add `from app.api.settings import get_trusted_iframe_hosts` and change both `sanitize_html(payload.content_html)` calls (lines ~51 and ~77) to:
```python
sanitize_html(payload.content_html, extra_iframe_hosts=get_trusted_iframe_hosts(session))
```
In `backend/app/api/review.py`: same import, same change at both call sites (lines ~91 and ~124).

- [ ] **Step 5: Run the backend suite**

Run: `cd backend && poetry run pytest -q`
Expected: only the 2 known pre-existing `test_review_api.py` failures; everything else PASS.

- [ ] **Step 6: Commit**

```bash
git add backend/app/api/settings.py backend/app/api/pages.py backend/app/api/review.py backend/tests/test_settings_api.py
git commit -m "feat: store admin-trusted iframe hosts and honor them on page saves"
```

---

### Task 3: Settings store + admin portal hosts section

**Files:**
- Modify: `frontend/src/stores/settings.ts`, `frontend/src/views/AdminSettingsView.vue`
- Test: `frontend/src/stores/__tests__/settings.test.ts`, `frontend/src/views/__tests__/AdminSettingsView.test.ts`

**Interfaces:**
- Consumes: Task 2 API shape.
- Produces: store state `trustedIframeHosts: string[]`, action `updateTrustedIframeHosts(hosts: string[]): Promise<void>`; testids `admin-host-input`, `admin-host-add`, `admin-host-remove-<host>`, `admin-hosts-save`, `admin-hosts-saved-message`. Task 4's editor reads `settingsStore.trustedIframeHosts`.

- [ ] **Step 1: Write the failing tests**

Append to the `describe` in `frontend/src/stores/__tests__/settings.test.ts`:
```ts
it("loads and updates trusted iframe hosts", async () => {
  const store = useSettingsStore();
  expect(store.trustedIframeHosts).toEqual([]);
  vi.mocked(apiClient.get).mockResolvedValue({
    data: { public_theme: "classic", trusted_iframe_hosts: ["scribehow.com"] },
  });
  await store.fetchSiteSettings();
  expect(store.trustedIframeHosts).toEqual(["scribehow.com"]);

  vi.mocked(apiClient.put).mockResolvedValue({ data: {} });
  await store.updateTrustedIframeHosts(["scribehow.com", "loom.com"]);
  expect(apiClient.put).toHaveBeenCalledWith("/settings/site", {
    trusted_iframe_hosts: ["scribehow.com", "loom.com"],
  });
  expect(store.trustedIframeHosts).toEqual(["scribehow.com", "loom.com"]);
});
```

Append to the `describe` in `frontend/src/views/__tests__/AdminSettingsView.test.ts`:
```ts
it("adds, removes, and saves trusted embed hosts", async () => {
  const settingsStore = useSettingsStore();
  settingsStore.trustedIframeHosts = ["loom.com"];
  vi.spyOn(settingsStore, "fetchSiteSettings").mockResolvedValue();
  const updateSpy = vi.spyOn(settingsStore, "updateTrustedIframeHosts").mockResolvedValue();

  const wrapper = mount(AdminSettingsView);
  await flushPromises();

  await wrapper.find('[data-testid="admin-host-input"]').setValue("ScribeHow.com");
  await wrapper.find('[data-testid="admin-host-add"]').trigger("click");
  await wrapper.find('[data-testid="admin-host-remove-loom.com"]').trigger("click");
  await wrapper.find('[data-testid="admin-hosts-save"]').trigger("click");
  await flushPromises();

  expect(updateSpy).toHaveBeenCalledWith(["scribehow.com"]);
  expect(wrapper.find('[data-testid="admin-hosts-saved-message"]').exists()).toBe(true);
});
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd frontend && npx vitest run src/stores/__tests__/settings.test.ts src/views/__tests__/AdminSettingsView.test.ts`
Expected: FAIL — `trustedIframeHosts` undefined / testids missing.

- [ ] **Step 3: Implement store + view**

In `frontend/src/stores/settings.ts`:
- state: `state: () => ({ publicTheme: "classic" as PublicTheme, trustedIframeHosts: [] as string[] })`
- in `fetchSiteSettings`, after setting the theme add:
```ts
        this.trustedIframeHosts = Array.isArray(response.data.trusted_iframe_hosts)
          ? response.data.trusted_iframe_hosts
          : [];
```
(and in the `catch`, leave `trustedIframeHosts` as-is).
- new action:
```ts
    async updateTrustedIframeHosts(hosts: string[]) {
      await apiClient.put("/settings/site", { trusted_iframe_hosts: hosts });
      this.trustedIframeHosts = hosts;
    },
```

In `frontend/src/views/AdminSettingsView.vue` script, add:
```ts
const hosts = ref<string[]>([]);
const newHost = ref("");
const hostError = ref("");
const hostsSaved = ref(false);
const HOSTNAME_RE = /^[a-z0-9-]{1,63}(\.[a-z0-9-]{1,63})+$/;
```
Inside `onMounted`, after `selected.value = ...` add `hosts.value = [...settingsStore.trustedIframeHosts];`
Add functions:
```ts
function addHost() {
  const host = newHost.value.trim().toLowerCase();
  hostError.value = "";
  if (!HOSTNAME_RE.test(host)) {
    hostError.value = "Enter a bare hostname like scribehow.com (no https:// or path).";
    return;
  }
  if (!hosts.value.includes(host)) {
    hosts.value.push(host);
  }
  newHost.value = "";
}

function removeHost(host: string) {
  hosts.value = hosts.value.filter((h) => h !== host);
}

async function saveHosts() {
  hostsSaved.value = false;
  hostError.value = "";
  try {
    await settingsStore.updateTrustedIframeHosts(hosts.value);
    hostsSaved.value = true;
  } catch {
    hostError.value = "Failed to save trusted hosts.";
  }
}
```
Template — append inside `<main>` after the theme Save button `<div>`:
```html
<h2 class="text-lg font-semibold mt-8">Trusted embed hosts</h2>
<p class="text-sm text-gray-600">
  Iframe embeds are only allowed from these sites. YouTube and Vimeo are always trusted.
</p>
<div class="flex flex-wrap gap-2">
  <span class="text-xs bg-gray-100 text-gray-600 rounded-full px-3 py-1">youtube.com (built-in)</span>
  <span class="text-xs bg-gray-100 text-gray-600 rounded-full px-3 py-1">vimeo.com (built-in)</span>
  <span
    v-for="host in hosts"
    :key="host"
    class="text-xs bg-blue-50 text-blue-800 rounded-full px-3 py-1 flex items-center gap-2"
  >
    {{ host }}
    <button type="button" :data-testid="`admin-host-remove-${host}`" class="text-blue-800 hover:text-red-700" @click="removeHost(host)">✕</button>
  </span>
</div>
<div class="flex gap-2">
  <input
    v-model="newHost"
    data-testid="admin-host-input"
    type="text"
    placeholder="e.g. scribehow.com"
    class="border rounded px-3 py-1.5 text-sm"
    @keydown.enter.prevent="addHost"
  />
  <button type="button" data-testid="admin-host-add" class="border rounded px-3 py-1.5 text-sm hover:bg-gray-50" @click="addHost">Add</button>
  <button type="button" data-testid="admin-hosts-save" class="bg-blue-600 text-white rounded px-4 py-1.5 text-sm" @click="saveHosts">Save hosts</button>
</div>
<p v-if="hostError" class="text-red-700 text-sm">{{ hostError }}</p>
<p v-if="hostsSaved" data-testid="admin-hosts-saved-message" class="text-green-700 text-sm">Trusted hosts saved.</p>
```

- [ ] **Step 4: Run tests**

Run: `npx vitest run src/stores/__tests__/settings.test.ts src/views/__tests__/AdminSettingsView.test.ts` — expected: PASS. Then `npm test` — expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add frontend/src/stores/settings.ts frontend/src/stores/__tests__/settings.test.ts frontend/src/views/AdminSettingsView.vue frontend/src/views/__tests__/AdminSettingsView.test.ts
git commit -m "feat: manage trusted embed hosts in admin settings"
```

---

### Task 4: Editor embeds iframes for trusted hosts

**Files:**
- Create: `frontend/src/editor/EmbedNode.ts`
- Modify: `frontend/src/components/RichTextEditor.vue`
- Test: `frontend/src/components/__tests__/RichTextEditor.test.ts`

**Interfaces:**
- Consumes: `settingsStore.trustedIframeHosts` (Task 3).
- Produces: TipTap command `setIframeEmbed({ src })`; embed dispatch order YouTube → Vimeo → trusted host iframe → `<video>` fallback.

- [ ] **Step 1: Write the failing tests**

`RichTextEditor.test.ts` currently mounts without Pinia; the editor will now use the settings store, so add Pinia to the test setup. Add imports:
```ts
import { createPinia, setActivePinia } from "pinia";
import { useSettingsStore } from "../../stores/settings";
```
Replace `mountEditor` with a version that installs a shared Pinia (so tests can seed store state before mounting):
```ts
let pinia: ReturnType<typeof createPinia>;

function mountEditor() {
  return mount(RichTextEditor, { props: { modelValue: "<p>hi</p>" }, global: { plugins: [pinia] } });
}
```
and in `beforeEach`:
```ts
    pinia = createPinia();
    setActivePinia(pinia);
```
Then append tests:
```ts
it("embeds an iframe for URLs from admin-trusted hosts", async () => {
  useSettingsStore().trustedIframeHosts = ["scribehow.com"];
  const wrapper = mountEditor();
  await wrapper.vm.$nextTick();
  await wrapper.find('[data-testid="toolbar-video"]').trigger("click");
  await wrapper.find('[data-testid="video-url-input"]').setValue(
    "https://scribehow.com/embed-preview/Some_Guide?as=video",
  );
  await wrapper.find('[data-testid="video-embed-button"]').trigger("click");
  const emissions = wrapper.emitted("update:modelValue")!;
  const html = String(emissions[emissions.length - 1][0]);
  expect(html).toContain("<iframe");
  expect(html).toContain("scribehow.com/embed-preview/Some_Guide");
});

it("still uses a video tag for hosts that are not trusted", async () => {
  useSettingsStore().trustedIframeHosts = ["scribehow.com"];
  const wrapper = mountEditor();
  await wrapper.vm.$nextTick();
  await wrapper.find('[data-testid="toolbar-video"]').trigger("click");
  await wrapper.find('[data-testid="video-url-input"]').setValue("https://cdn.example.com/movie.mp4");
  await wrapper.find('[data-testid="video-embed-button"]').trigger("click");
  const emissions = wrapper.emitted("update:modelValue")!;
  expect(String(emissions[emissions.length - 1][0])).toContain("<video");
});
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `npx vitest run src/components/__tests__/RichTextEditor.test.ts`
Expected: the two new tests FAIL (no iframe inserted).

- [ ] **Step 3: Create the embed node and wire the dispatch**

Create `frontend/src/editor/EmbedNode.ts`:
```ts
import { Node, mergeAttributes } from "@tiptap/core";

declare module "@tiptap/core" {
  interface Commands<ReturnType> {
    iframeEmbed: {
      setIframeEmbed: (options: { src: string }) => ReturnType;
    };
  }
}

export const EmbedNode = Node.create({
  name: "iframeEmbed",
  group: "block",
  atom: true,

  addAttributes() {
    return {
      src: { default: null },
    };
  },

  parseHTML() {
    return [
      {
        tag: 'iframe:not([src*="youtube.com"]):not([src*="youtube-nocookie.com"]):not([src*="player.vimeo.com"])',
      },
    ];
  },

  renderHTML({ HTMLAttributes }) {
    return [
      "iframe",
      mergeAttributes(
        {
          width: "100%",
          height: "480",
          frameborder: "0",
          allowfullscreen: "true",
        },
        HTMLAttributes,
      ),
    ];
  },

  addCommands() {
    return {
      setIframeEmbed:
        (options) =>
        ({ commands }) =>
          commands.insertContent({ type: this.name, attrs: options }),
    };
  },
});
```

In `frontend/src/components/RichTextEditor.vue`:
- imports: `import { EmbedNode } from "../editor/EmbedNode";` and `import { useSettingsStore } from "../stores/settings";`
- after the `emit` declaration: `const settingsStore = useSettingsStore();`
- add `EmbedNode` to the `extensions` array (after `VimeoNode`).
- in `embedVideo()`, replace the final `else` branch:
```ts
  } else {
    editor.value?.chain().focus().setVideo({ src: url }).run();
  }
```
with:
```ts
  } else if (
    settingsStore.trustedIframeHosts.some(
      (trusted) => host === trusted.toLowerCase() || host.endsWith("." + trusted.toLowerCase()),
    )
  ) {
    editor.value?.chain().focus().setIframeEmbed({ src: url }).run();
  } else {
    editor.value?.chain().focus().setVideo({ src: url }).run();
  }
```

- [ ] **Step 4: Run tests**

Run: `npx vitest run src/components/__tests__/RichTextEditor.test.ts` — expected: PASS (11). Then `npm test` — expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add frontend/src/editor/EmbedNode.ts frontend/src/components/RichTextEditor.vue frontend/src/components/__tests__/RichTextEditor.test.ts
git commit -m "feat: editor embeds iframes for admin-trusted hosts"
```

---

### Task 5: Browser verification

**Files:** none.

- [ ] **Step 1: Verify end-to-end**

1. As admin on `/admin/settings`: add `scribehow.com`, Save → reload → host persists.
2. In the editor, paste the ScribeHow URL → an iframe embed appears (interactive player).
3. Save draft → sanitizer round-trip: run the saved HTML through `sanitize_html` with the stored hosts and confirm the ScribeHow iframe survives while `evil.example.com` iframes are stripped.
4. Paste an unknown-host URL → still becomes a `<video>` tag.
