# Video Upload + Embed Support Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Let editors upload video files, paste direct video URLs, and embed YouTube/Vimeo — all rendering safely on public pages.

**Architecture:** Backend allows the `<video>` tag through the sanitizer (iframe host allowlist untouched) and adds a `/uploads/video` endpoint that rejects non-video content types. Frontend adds two small TipTap nodes (`video`, `vimeo` iframe) and replaces the Video button's `prompt()` with an inline panel offering URL embed + file upload.

**Tech Stack:** FastAPI + nh3 (backend), Vue 3 + TipTap custom nodes (frontend), pytest/Vitest.

## Global Constraints

- `_TRUSTED_IFRAME_HOSTS` and `_IframeFilter` in `sanitize.py` MUST NOT be modified.
- No new npm/Poetry dependencies.
- Unsupported-URL copy, verbatim: `Unsupported video URL — use YouTube, Vimeo, or a direct video file link (.mp4/.webm/.ogg)`.
- Commits end with `Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>`.

---

### Task 1: Sanitizer allows `<video>`

**Files:**
- Modify: `backend/app/services/sanitize.py` (only `_ALLOWED_TAGS` / `_ALLOWED_ATTRIBUTES`)
- Test: `backend/tests/test_sanitize.py`

**Interfaces:**
- Consumes: existing `sanitize_html(raw_html: str) -> str`.
- Produces: sanitized output preserving `<video src controls width height poster preload>`; everything else unchanged.

- [ ] **Step 1: Write the failing tests**

Append to `backend/tests/test_sanitize.py`:
```python
def test_video_tag_with_src_and_controls_survives():
    html = '<video src="https://fileshare.profit365.in/knowledge-base-uploads/a.mp4" controls="true"></video>'
    result = sanitize_html(html)
    assert "<video" in result
    assert 'src="https://fileshare.profit365.in/knowledge-base-uploads/a.mp4"' in result
    assert "controls" in result


def test_video_event_handler_attributes_are_stripped():
    html = '<video src="https://example.com/a.mp4" onerror="alert(1)" controls></video>'
    result = sanitize_html(html)
    assert "onerror" not in result
    assert "<video" in result


def test_untrusted_iframe_still_stripped_after_video_support():
    html = '<iframe src="https://evil.example.com/embed"></iframe><video src="https://example.com/a.mp4" controls></video>'
    result = sanitize_html(html)
    assert "evil.example.com" not in result
    assert "<video" in result
```
(Match the existing import style at the top of the file — it already imports `sanitize_html`.)

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd backend && poetry run pytest tests/test_sanitize.py -v -k video`
Expected: FAIL — `<video` removed from output.

- [ ] **Step 3: Implement**

In `backend/app/services/sanitize.py` change `_ALLOWED_TAGS` to include `"video"`:
```python
_ALLOWED_TAGS = {
    "p", "br", "strong", "em", "u", "s", "ul", "ol", "li", "a", "img",
    "h1", "h2", "h3", "h4", "blockquote", "code", "pre",
    "table", "thead", "tbody", "tr", "td", "th", "iframe", "video",
}
```
and add to `_ALLOWED_ATTRIBUTES`:
```python
    "video": {"src", "controls", "width", "height", "poster", "preload"},
```

- [ ] **Step 4: Run tests**

Run: `cd backend && poetry run pytest tests/test_sanitize.py -v`
Expected: PASS (all, including pre-existing iframe hardening tests).

- [ ] **Step 5: Commit**

```bash
git add backend/app/services/sanitize.py backend/tests/test_sanitize.py
git commit -m "feat: allow video tag through sanitizer"
```

---

### Task 2: POST /uploads/video endpoint

**Files:**
- Modify: `backend/app/api/uploads.py`
- Test: `backend/tests/test_uploads_api.py`

**Interfaces:**
- Consumes: `upload_file(contents, filename, content_type) -> str` (app.services.storage), `get_current_user`, `require_roles`.
- Produces: `POST /uploads/video` → 200 `{"url": str}` for `video/*` content types; 400 `{"detail": "Only video files are accepted"}` otherwise. Frontend Task 3 posts FormData here.

- [ ] **Step 1: Write the failing tests**

Append to `backend/tests/test_uploads_api.py` (reuse its existing `_client` / `_editor` helpers and imports):
```python
def test_upload_video_returns_url(session):
    editor = _editor(session)
    client = _client(session)
    with patch("app.api.uploads.upload_file", return_value="https://minio.local/bucket/v.mp4"):
        response = client.post(
            "/uploads/video",
            files={"file": ("v.mp4", io.BytesIO(b"fake-video-bytes"), "video/mp4")},
            headers={"Authorization": f"Bearer {create_access_token(editor.id)}"},
        )
    assert response.status_code == 200
    assert response.json()["url"] == "https://minio.local/bucket/v.mp4"
    app.dependency_overrides.clear()


def test_upload_video_rejects_non_video_content_type(session):
    editor = _editor(session)
    client = _client(session)
    response = client.post(
        "/uploads/video",
        files={"file": ("x.png", io.BytesIO(b"fake"), "image/png")},
        headers={"Authorization": f"Bearer {create_access_token(editor.id)}"},
    )
    assert response.status_code == 400
    assert response.json()["detail"] == "Only video files are accepted"
    app.dependency_overrides.clear()
```
Note: `_editor` creates a unique email; if it collides across tests in one transaction, give the second test its own helper call — the fixture rolls back per test, so reuse is fine.

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd backend && poetry run pytest tests/test_uploads_api.py -v`
Expected: new tests FAIL with 404 (route missing).

- [ ] **Step 3: Implement**

In `backend/app/api/uploads.py`, change the fastapi import line to include `HTTPException` and append:
```python
@router.post("/video")
async def upload_video(
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    _: None = Depends(require_roles("editor", "reviewer", "admin")),
):
    if not (file.content_type or "").startswith("video/"):
        raise HTTPException(status_code=400, detail="Only video files are accepted")
    contents = await file.read()
    url = upload_file(contents, file.filename, file.content_type)
    return {"url": url}
```

- [ ] **Step 4: Run tests**

Run: `cd backend && poetry run pytest tests/test_uploads_api.py tests/test_sanitize.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/app/api/uploads.py backend/tests/test_uploads_api.py
git commit -m "feat: add /uploads/video endpoint with content-type validation"
```

---

### Task 3: Editor video panel (embed URL + upload) with TipTap nodes

**Files:**
- Create: `frontend/src/editor/VideoNode.ts`, `frontend/src/editor/VimeoNode.ts`
- Modify: `frontend/src/components/RichTextEditor.vue`, `frontend/src/style.css`
- Test: `frontend/src/components/__tests__/RichTextEditor.test.ts`

**Interfaces:**
- Consumes: `/uploads/video` (Task 2), `apiClient`, existing `setYoutubeVideo`.
- Produces: TipTap commands `setVideo({ src })` and `setVimeoVideo({ src })`; testids `video-url-input`, `video-embed-button`, `video-upload-button`, `video-url-error`; exposed `uploadVideo(file: File)` for tests; `toolbar-video` now toggles the panel.

- [ ] **Step 1: Write the failing tests**

Append inside the `describe` block of `frontend/src/components/__tests__/RichTextEditor.test.ts`:
```ts
async function openVideoPanel(wrapper: ReturnType<typeof mountEditor>) {
  await wrapper.find('[data-testid="toolbar-video"]').trigger("click");
}

it("embeds a Vimeo URL as a player.vimeo.com iframe", async () => {
  const wrapper = mountEditor();
  await wrapper.vm.$nextTick();
  await openVideoPanel(wrapper);
  await wrapper.find('[data-testid="video-url-input"]').setValue("https://vimeo.com/123456");
  await wrapper.find('[data-testid="video-embed-button"]').trigger("click");
  const emissions = wrapper.emitted("update:modelValue")!;
  expect(String(emissions[emissions.length - 1][0])).toContain("https://player.vimeo.com/video/123456");
});

it("inserts a video element for a direct .mp4 URL", async () => {
  const wrapper = mountEditor();
  await wrapper.vm.$nextTick();
  await openVideoPanel(wrapper);
  await wrapper.find('[data-testid="video-url-input"]').setValue("https://cdn.example.com/movie.mp4");
  await wrapper.find('[data-testid="video-embed-button"]').trigger("click");
  const emissions = wrapper.emitted("update:modelValue")!;
  expect(String(emissions[emissions.length - 1][0])).toContain("<video");
  expect(String(emissions[emissions.length - 1][0])).toContain("movie.mp4");
});

it("shows an error for unsupported video URLs and inserts nothing", async () => {
  const wrapper = mountEditor();
  await wrapper.vm.$nextTick();
  await openVideoPanel(wrapper);
  await wrapper.find('[data-testid="video-url-input"]').setValue("https://example.com/watch?v=1");
  await wrapper.find('[data-testid="video-embed-button"]').trigger("click");
  expect(wrapper.find('[data-testid="video-url-error"]').text()).toContain("Unsupported video URL");
});

it("uploads a video file and inserts the returned URL", async () => {
  vi.mocked(apiClient.post).mockResolvedValue({ data: { url: "http://x/clip.webm" } });
  const wrapper = mountEditor();
  await wrapper.vm.$nextTick();
  await (wrapper.vm as any).uploadVideo(new File(["v"], "clip.webm", { type: "video/webm" }));
  await flushPromises();
  expect(apiClient.post).toHaveBeenCalledWith("/uploads/video", expect.any(FormData));
  expect(wrapper.emitted("update:modelValue")!.some((args) => String(args[0]).includes("clip.webm"))).toBe(true);
});
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd frontend && npx vitest run src/components/__tests__/RichTextEditor.test.ts`
Expected: FAIL — `video-url-input` not found, `uploadVideo` not a function.

- [ ] **Step 3: Create the TipTap nodes**

Create `frontend/src/editor/VideoNode.ts`:
```ts
import { Node, mergeAttributes } from "@tiptap/core";

declare module "@tiptap/core" {
  interface Commands<ReturnType> {
    videoNode: {
      setVideo: (options: { src: string }) => ReturnType;
    };
  }
}

export const VideoNode = Node.create({
  name: "video",
  group: "block",
  atom: true,

  addAttributes() {
    return {
      src: { default: null },
      controls: { default: "true" },
    };
  },

  parseHTML() {
    return [{ tag: "video[src]" }];
  },

  renderHTML({ HTMLAttributes }) {
    return ["video", mergeAttributes(HTMLAttributes)];
  },

  addCommands() {
    return {
      setVideo:
        (options) =>
        ({ commands }) =>
          commands.insertContent({ type: this.name, attrs: options }),
    };
  },
});
```

Create `frontend/src/editor/VimeoNode.ts`:
```ts
import { Node, mergeAttributes } from "@tiptap/core";

declare module "@tiptap/core" {
  interface Commands<ReturnType> {
    vimeoNode: {
      setVimeoVideo: (options: { src: string }) => ReturnType;
    };
  }
}

export const VimeoNode = Node.create({
  name: "vimeo",
  group: "block",
  atom: true,

  addAttributes() {
    return {
      src: { default: null },
    };
  },

  parseHTML() {
    return [{ tag: 'iframe[src*="player.vimeo.com"]' }];
  },

  renderHTML({ HTMLAttributes }) {
    return [
      "iframe",
      mergeAttributes(
        {
          width: "640",
          height: "360",
          frameborder: "0",
          allow: "autoplay; fullscreen; picture-in-picture",
          allowfullscreen: "true",
        },
        HTMLAttributes,
      ),
    ];
  },

  addCommands() {
    return {
      setVimeoVideo:
        (options) =>
        ({ commands }) =>
          commands.insertContent({ type: this.name, attrs: options }),
    };
  },
});
```

- [ ] **Step 4: Wire the editor panel**

In `frontend/src/components/RichTextEditor.vue`:

Imports:
```ts
import { VideoNode } from "../editor/VideoNode";
import { VimeoNode } from "../editor/VimeoNode";
```
Add `VideoNode, VimeoNode` to the `extensions` array (after `Youtube`).

Replace `insertVideo()` with:
```ts
const showVideoPanel = ref(false);
const videoUrl = ref("");
const videoError = ref("");
const UNSUPPORTED_VIDEO_MSG =
  "Unsupported video URL — use YouTube, Vimeo, or a direct video file link (.mp4/.webm/.ogg)";

function toggleVideoPanel() {
  showVideoPanel.value = !showVideoPanel.value;
  videoError.value = "";
}

function embedVideo() {
  const url = videoUrl.value.trim();
  videoError.value = "";
  if (!url) return;
  let parsed: URL;
  try {
    parsed = new URL(url);
  } catch {
    videoError.value = UNSUPPORTED_VIDEO_MSG;
    return;
  }
  const host = parsed.hostname.toLowerCase();
  if (host === "youtu.be" || host === "youtube.com" || host.endsWith(".youtube.com")) {
    editor.value?.chain().focus().setYoutubeVideo({ src: url }).run();
  } else if (host === "vimeo.com" || host.endsWith(".vimeo.com")) {
    const match = parsed.pathname.match(/(\d+)/);
    if (!match) {
      videoError.value = UNSUPPORTED_VIDEO_MSG;
      return;
    }
    editor.value?.chain().focus().setVimeoVideo({ src: `https://player.vimeo.com/video/${match[1]}` }).run();
  } else if (/\.(mp4|webm|ogg)$/i.test(parsed.pathname)) {
    editor.value?.chain().focus().setVideo({ src: url }).run();
  } else {
    videoError.value = UNSUPPORTED_VIDEO_MSG;
    return;
  }
  videoUrl.value = "";
  showVideoPanel.value = false;
}

async function uploadVideo(file: File) {
  uploadError.value = "";
  uploading.value = true;
  try {
    const formData = new FormData();
    formData.append("file", file);
    const response = await apiClient.post("/uploads/video", formData);
    editor.value?.chain().focus().setVideo({ src: response.data.url }).run();
    showVideoPanel.value = false;
  } catch {
    uploadError.value = "Video upload failed. Please try again.";
  } finally {
    uploading.value = false;
  }
}

function pickVideoFile() {
  const input = document.createElement("input");
  input.type = "file";
  input.accept = "video/*";
  input.onchange = () => {
    const file = input.files?.[0];
    if (file) uploadVideo(file);
  };
  input.click();
}
```
Change `defineExpose({ uploadImage });` to `defineExpose({ uploadImage, uploadVideo });`.
Change the ▶ Video button's `@click="insertVideo"` to `@click="toggleVideoPanel"` and its `:class="btnClass()"` to `:class="btnClass(showVideoPanel)"`.
Add `"video"` to the turndown keep list: `turndown.keep(["iframe", "table", "img", "video"]);`

Template — insert after the table-controls row (before the upload-error `<p>`):
```html
<div v-if="showVideoPanel && mode === 'rich'" class="flex flex-wrap items-center gap-2 border-b p-2 bg-gray-50 text-sm">
  <input
    v-model="videoUrl"
    data-testid="video-url-input"
    type="url"
    placeholder="YouTube / Vimeo / direct .mp4 URL"
    class="flex-1 min-w-48 border rounded px-2 py-1"
    @keydown.enter.prevent="embedVideo"
  />
  <button type="button" data-testid="video-embed-button" class="border rounded px-3 py-1 hover:bg-gray-100" @click="embedVideo">
    Embed
  </button>
  <button
    type="button"
    data-testid="video-upload-button"
    class="border rounded px-3 py-1 hover:bg-gray-100"
    :disabled="uploading"
    @click="pickVideoFile"
  >
    {{ uploading ? "Uploading…" : "Upload video…" }}
  </button>
  <p v-if="videoError" data-testid="video-url-error" class="w-full text-red-700">{{ videoError }}</p>
</div>
```

In `frontend/src/style.css` append:
```css
.prose video {
  width: 100%;
  border-radius: 0.5rem;
}
```

- [ ] **Step 5: Run tests**

Run: `cd frontend && npx vitest run src/components/__tests__/RichTextEditor.test.ts` — expected: PASS (9 tests). Then `npm test` — expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add frontend/src/editor frontend/src/components/RichTextEditor.vue frontend/src/components/__tests__/RichTextEditor.test.ts frontend/src/style.css
git commit -m "feat: video panel with file upload, direct URLs, and Vimeo embeds"
```

---

### Task 4: Manual end-to-end verification

**Files:** none.

- [ ] **Step 1: Verify in the browser** (on `/admin/pages/99/edit`)

1. ▶ Video opens the panel; paste a YouTube URL → embed appears; paste `https://vimeo.com/76979871` → Vimeo player iframe appears.
2. Paste a direct `.mp4` URL → inline `<video>` player appears and plays.
3. Upload a small `.mp4` via "Upload video…" → player appears with the MinIO URL; the URL returns 200.
4. Paste `https://example.com/page` → error message, nothing inserted.
5. Save draft → publish → public page shows all three video types; markdown mode shows the `<video>`/iframe HTML inline and round-trips.
