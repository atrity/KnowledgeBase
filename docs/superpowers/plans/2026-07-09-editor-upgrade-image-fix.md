# Editor Upgrade + Image Upload Fix Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make uploaded images publicly viewable (fix 403 from remote MinIO) and rework the TipTap editor into a full-width, full-toolbar editor with image upload, video embed, and table controls.

**Architecture:** Part 1 is an infra fix — apply an anonymous-download bucket policy to the remote MinIO bucket via a small boto3 script kept in `backend/scripts/`. Parts 2–3 are frontend-only: rework `RichTextEditor.vue` in place (all TipTap extensions already installed) and widen `EditPageView.vue`/`AddPageView.vue` with a preview toggle replacing the always-on side preview.

**Tech Stack:** Vue 3 + TypeScript + TipTap 2.9 + Tailwind 4 (frontend), FastAPI + boto3 (backend), Vitest + @vue/test-utils (tests).

## Global Constraints

- No new npm dependencies — all required TipTap extensions are already in `frontend/package.json`.
- Frontend tests run from `frontend/`: `npm test` (vitest run) or `npx vitest run <file>`.
- Backend commands run from `backend/` via Poetry only.
- Commit messages: conventional-commit style, ending with `Co-Authored-By: Claude Fable 5 <noreply@anthropic.com>`.
- Existing `data-testid` attributes must keep working unless a step explicitly renames them.

---

### Task 1: Bucket policy script + apply to remote MinIO

**Files:**
- Create: `backend/scripts/set_bucket_policy.py`

**Interfaces:**
- Consumes: `app.config.get_settings()` (S3 settings from `.env`), `app.services.storage._s3_client()` and `upload_file()`.
- Produces: nothing consumed by later tasks — this makes uploaded-object URLs return 200 instead of 403.

- [ ] **Step 1: Reproduce the failure (verify it fails first)**

Run from `backend/`:
```bash
poetry run python -c "
from app.services.storage import upload_file
import urllib.request, urllib.error
url = upload_file(b'policy-check', 'policy-check.txt', 'text/plain')
try:
    print('fetch status:', urllib.request.urlopen(url).status)
except urllib.error.HTTPError as e:
    print('fetch status:', e.code)
"
```
Expected: `fetch status: 403`

- [ ] **Step 2: Write the policy script**

Create `backend/scripts/set_bucket_policy.py`:
```python
"""One-off/idempotent: allow anonymous downloads from the uploads bucket.

Remote MinIO buckets don't get the `mc anonymous set download` treatment that
docker-compose applies locally, so uploaded images 403 without this policy.
"""
import json

from app.config import get_settings
from app.services.storage import _s3_client


def main() -> None:
    settings = get_settings()
    policy = {
        "Version": "2012-10-17",
        "Statement": [
            {
                "Effect": "Allow",
                "Principal": {"AWS": ["*"]},
                "Action": ["s3:GetObject"],
                "Resource": [f"arn:aws:s3:::{settings.s3_bucket}/*"],
            }
        ],
    }
    _s3_client().put_bucket_policy(Bucket=settings.s3_bucket, Policy=json.dumps(policy))
    print(f"Applied anonymous-download policy to bucket {settings.s3_bucket!r}")


if __name__ == "__main__":
    main()
```

- [ ] **Step 3: Apply the policy**

Run from `backend/`:
```bash
poetry run python scripts/set_bucket_policy.py
```
Expected: `Applied anonymous-download policy to bucket 'knowledge-base-uploads'`

- [ ] **Step 4: Verify uploads are now fetchable**

Re-run the Step 1 command. Expected: `fetch status: 200`

- [ ] **Step 5: Commit**

```bash
git add backend/scripts/set_bucket_policy.py
git commit -m "fix: add script to apply anonymous-download policy to uploads bucket"
```

---

### Task 2: Rework RichTextEditor.vue (toolbar, size, upload feedback)

**Files:**
- Modify: `frontend/src/components/RichTextEditor.vue` (full rewrite of script+template)
- Test: `frontend/src/components/__tests__/RichTextEditor.test.ts`

**Interfaces:**
- Consumes: `apiClient` from `frontend/src/api/client.ts` (`apiClient.post("/uploads/image", formData)` → `{ data: { url: string } }`).
- Produces: same component API as before — props `{ modelValue: string }`, emits `update:modelValue`. Views keep using `<RichTextEditor v-model="content" />`. New `data-testid`s: `toolbar-image`, `toolbar-video`, `toolbar-table`, `toolbar-h1`, `toolbar-h2`, `toolbar-h3`, `toolbar-bullet-list`, `toolbar-ordered-list`, `toolbar-undo`, `toolbar-redo`, `editor-upload-error`. Existing `toolbar-bold` kept.

- [ ] **Step 1: Write the failing tests**

Replace `frontend/src/components/__tests__/RichTextEditor.test.ts` with:
```ts
import { describe, it, expect, vi, beforeEach } from "vitest";
import { mount, flushPromises } from "@vue/test-utils";
import RichTextEditor from "../RichTextEditor.vue";
import { apiClient } from "../../api/client";

vi.mock("../../api/client", () => ({
  apiClient: { post: vi.fn() },
}));

function mountEditor() {
  return mount(RichTextEditor, { props: { modelValue: "<p>hi</p>" } });
}

describe("RichTextEditor", () => {
  beforeEach(() => {
    vi.mocked(apiClient.post).mockReset();
  });

  it("renders the full toolbar", async () => {
    const wrapper = mountEditor();
    await wrapper.vm.$nextTick();
    for (const id of [
      "toolbar-bold",
      "toolbar-h1",
      "toolbar-h2",
      "toolbar-h3",
      "toolbar-bullet-list",
      "toolbar-ordered-list",
      "toolbar-undo",
      "toolbar-redo",
      "toolbar-image",
      "toolbar-video",
      "toolbar-table",
    ]) {
      expect(wrapper.find(`[data-testid="${id}"]`).exists()).toBe(true);
    }
  });

  it("shows an error message when image upload fails", async () => {
    vi.mocked(apiClient.post).mockRejectedValue(new Error("boom"));
    const wrapper = mountEditor();
    await wrapper.vm.$nextTick();
    // Call the upload handler directly with a fake file (file inputs can't be
    // driven programmatically in jsdom).
    await (wrapper.vm as any).uploadImage(new File(["x"], "x.png", { type: "image/png" }));
    await flushPromises();
    expect(wrapper.find('[data-testid="editor-upload-error"]').text()).toContain(
      "Image upload failed",
    );
  });

  it("inserts the uploaded image URL on success", async () => {
    vi.mocked(apiClient.post).mockResolvedValue({ data: { url: "http://x/img.png" } });
    const wrapper = mountEditor();
    await wrapper.vm.$nextTick();
    await (wrapper.vm as any).uploadImage(new File(["x"], "x.png", { type: "image/png" }));
    await flushPromises();
    expect(apiClient.post).toHaveBeenCalledWith("/uploads/image", expect.any(FormData));
    expect(wrapper.props("modelValue")).toBeDefined();
    expect(wrapper.emitted("update:modelValue")!.some((args) =>
      String(args[0]).includes('src="http://x/img.png"'),
    )).toBe(true);
  });
});
```

- [ ] **Step 2: Run tests to verify they fail**

Run from `frontend/`: `npx vitest run src/components/__tests__/RichTextEditor.test.ts`
Expected: FAIL — missing `toolbar-h1` etc., `uploadImage` not a function.

- [ ] **Step 3: Rewrite the component**

Replace `frontend/src/components/RichTextEditor.vue` with:
```vue
<script setup lang="ts">
import { onBeforeUnmount, ref, watch } from "vue";
import { useEditor, EditorContent } from "@tiptap/vue-3";
import StarterKit from "@tiptap/starter-kit";
import Image from "@tiptap/extension-image";
import Table from "@tiptap/extension-table";
import TableRow from "@tiptap/extension-table-row";
import TableCell from "@tiptap/extension-table-cell";
import TableHeader from "@tiptap/extension-table-header";
import Youtube from "@tiptap/extension-youtube";
import { apiClient } from "../api/client";

const props = defineProps<{ modelValue: string }>();
const emit = defineEmits<{ (e: "update:modelValue", value: string): void }>();

const uploading = ref(false);
const uploadError = ref("");

const editor = useEditor({
  content: props.modelValue,
  extensions: [
    StarterKit,
    Image,
    Table.configure({ resizable: true }),
    TableRow,
    TableCell,
    TableHeader,
    Youtube,
  ],
  editorProps: {
    attributes: {
      class: "prose max-w-none p-4 min-h-[500px] focus:outline-none",
    },
  },
  onUpdate: ({ editor }) => {
    emit("update:modelValue", editor.getHTML());
  },
});

watch(
  () => props.modelValue,
  (value) => {
    if (editor.value && value !== editor.value.getHTML()) {
      editor.value.commands.setContent(value, false);
    }
  },
);

onBeforeUnmount(() => {
  editor.value?.destroy();
});

async function uploadImage(file: File) {
  uploadError.value = "";
  uploading.value = true;
  try {
    const formData = new FormData();
    formData.append("file", file);
    const response = await apiClient.post("/uploads/image", formData);
    editor.value?.chain().focus().setImage({ src: response.data.url }).run();
  } catch {
    uploadError.value = "Image upload failed. Please try again.";
  } finally {
    uploading.value = false;
  }
}

function insertImage() {
  const input = document.createElement("input");
  input.type = "file";
  input.accept = "image/*";
  input.onchange = () => {
    const file = input.files?.[0];
    if (file) uploadImage(file);
  };
  input.click();
}

function insertVideo() {
  const url = window.prompt("YouTube URL:");
  if (url) {
    editor.value?.chain().focus().setYoutubeVideo({ src: url }).run();
  }
}

function insertTable() {
  editor.value?.chain().focus().insertTable({ rows: 3, cols: 3, withHeaderRow: true }).run();
}

function btnClass(active = false) {
  return [
    "px-2 py-1 rounded text-sm leading-none",
    active ? "bg-blue-100 text-blue-800" : "text-gray-700 hover:bg-gray-100",
  ];
}

defineExpose({ uploadImage });
</script>

<template>
  <div class="border rounded-lg bg-white">
    <div v-if="editor" class="flex flex-wrap items-center gap-1 border-b p-2 sticky top-0 bg-white rounded-t-lg z-10">
      <button type="button" :class="btnClass(editor.isActive('paragraph'))" title="Paragraph" @click="editor.chain().focus().setParagraph().run()">¶</button>
      <button type="button" data-testid="toolbar-h1" :class="btnClass(editor.isActive('heading', { level: 1 }))" title="Heading 1" @click="editor.chain().focus().toggleHeading({ level: 1 }).run()">H1</button>
      <button type="button" data-testid="toolbar-h2" :class="btnClass(editor.isActive('heading', { level: 2 }))" title="Heading 2" @click="editor.chain().focus().toggleHeading({ level: 2 }).run()">H2</button>
      <button type="button" data-testid="toolbar-h3" :class="btnClass(editor.isActive('heading', { level: 3 }))" title="Heading 3" @click="editor.chain().focus().toggleHeading({ level: 3 }).run()">H3</button>
      <span class="w-px h-5 bg-gray-200 mx-1"></span>
      <button type="button" data-testid="toolbar-bold" :class="[btnClass(editor.isActive('bold')), 'font-bold']" title="Bold" @click="editor.chain().focus().toggleBold().run()">B</button>
      <button type="button" :class="[btnClass(editor.isActive('italic')), 'italic']" title="Italic" @click="editor.chain().focus().toggleItalic().run()">I</button>
      <button type="button" :class="[btnClass(editor.isActive('strike')), 'line-through']" title="Strikethrough" @click="editor.chain().focus().toggleStrike().run()">S</button>
      <span class="w-px h-5 bg-gray-200 mx-1"></span>
      <button type="button" data-testid="toolbar-bullet-list" :class="btnClass(editor.isActive('bulletList'))" title="Bullet list" @click="editor.chain().focus().toggleBulletList().run()">• List</button>
      <button type="button" data-testid="toolbar-ordered-list" :class="btnClass(editor.isActive('orderedList'))" title="Numbered list" @click="editor.chain().focus().toggleOrderedList().run()">1. List</button>
      <button type="button" :class="btnClass(editor.isActive('blockquote'))" title="Blockquote" @click="editor.chain().focus().toggleBlockquote().run()">❝</button>
      <button type="button" :class="btnClass(editor.isActive('codeBlock'))" title="Code block" @click="editor.chain().focus().toggleCodeBlock().run()">{ }</button>
      <button type="button" :class="btnClass()" title="Horizontal rule" @click="editor.chain().focus().setHorizontalRule().run()">―</button>
      <span class="w-px h-5 bg-gray-200 mx-1"></span>
      <button type="button" data-testid="toolbar-image" :class="btnClass()" :disabled="uploading" title="Upload image" @click="insertImage">
        {{ uploading ? "Uploading…" : "🖼 Image" }}
      </button>
      <button type="button" data-testid="toolbar-video" :class="btnClass()" title="Embed YouTube video" @click="insertVideo">▶ Video</button>
      <button type="button" data-testid="toolbar-table" :class="btnClass()" title="Insert table" @click="insertTable">⊞ Table</button>
      <span class="w-px h-5 bg-gray-200 mx-1"></span>
      <button type="button" data-testid="toolbar-undo" :class="btnClass()" title="Undo" @click="editor.chain().focus().undo().run()">↺</button>
      <button type="button" data-testid="toolbar-redo" :class="btnClass()" title="Redo" @click="editor.chain().focus().redo().run()">↻</button>
    </div>
    <div v-if="editor?.isActive('table')" class="flex flex-wrap items-center gap-1 border-b p-2 bg-gray-50 text-sm">
      <button type="button" :class="btnClass()" @click="editor!.chain().focus().addRowAfter().run()">+ Row</button>
      <button type="button" :class="btnClass()" @click="editor!.chain().focus().addColumnAfter().run()">+ Column</button>
      <button type="button" :class="btnClass()" @click="editor!.chain().focus().deleteRow().run()">− Row</button>
      <button type="button" :class="btnClass()" @click="editor!.chain().focus().deleteColumn().run()">− Column</button>
      <button type="button" :class="[btnClass(), 'text-red-700']" @click="editor!.chain().focus().deleteTable().run()">Delete table</button>
    </div>
    <p v-if="uploadError" data-testid="editor-upload-error" class="text-red-700 text-sm px-4 pt-2">
      {{ uploadError }}
    </p>
    <editor-content :editor="editor" class="max-h-[75vh] overflow-y-auto" />
  </div>
</template>
```

- [ ] **Step 4: Run the component tests**

Run from `frontend/`: `npx vitest run src/components/__tests__/RichTextEditor.test.ts`
Expected: PASS (3 tests)

- [ ] **Step 5: Run the whole frontend suite (guard against regressions)**

Run from `frontend/`: `npm test`
Expected: PASS (views using the editor still mount)

- [ ] **Step 6: Commit**

```bash
git add frontend/src/components/RichTextEditor.vue frontend/src/components/__tests__/RichTextEditor.test.ts
git commit -m "feat: full-toolbar TipTap editor with upload feedback and table controls"
```

---

### Task 3: EditPageView full-width layout with preview toggle

**Files:**
- Modify: `frontend/src/views/EditPageView.vue` (template only)
- Test: `frontend/src/views/__tests__/EditPageView.test.ts`

**Interfaces:**
- Consumes: `RichTextEditor` v-model API from Task 2 (unchanged).
- Produces: `data-testid="edit-page-preview-toggle"` button; `data-testid="edit-page-preview"` pane now rendered only when toggled on.

- [ ] **Step 1: Add failing test**

Add to the existing `describe` block in `frontend/src/views/__tests__/EditPageView.test.ts` (follow the file's existing mount/mocking pattern for router and stores):
```ts
it("hides the preview until the toggle is clicked", async () => {
  const wrapper = await mountEditPageView(); // reuse the file's existing mount helper/pattern
  expect(wrapper.find('[data-testid="edit-page-preview"]').exists()).toBe(false);
  await wrapper.find('[data-testid="edit-page-preview-toggle"]').trigger("click");
  expect(wrapper.find('[data-testid="edit-page-preview"]').exists()).toBe(true);
});
```
If the file has no shared mount helper, replicate the mounting/mock setup used by its existing tests inside this test.

- [ ] **Step 2: Run test to verify it fails**

Run: `npx vitest run src/views/__tests__/EditPageView.test.ts`
Expected: FAIL — `edit-page-preview-toggle` not found.

- [ ] **Step 3: Update the template**

In `frontend/src/views/EditPageView.vue`:

Add to the script section:
```ts
const showPreview = ref(false);
```

Change `<main class="p-8 max-w-4xl mx-auto flex flex-col gap-4">` to:
```html
<main class="p-8 max-w-7xl mx-auto flex flex-col gap-4">
```

Replace the editor/preview grid:
```html
<div class="grid grid-cols-2 gap-4">
  <RichTextEditor v-model="content" />
  <div data-testid="edit-page-preview" class="prose max-w-none border rounded p-4 overflow-auto" v-html="content"></div>
</div>
```
with:
```html
<div class="flex items-center justify-between">
  <h2 class="text-lg font-semibold">Content</h2>
  <button
    type="button"
    data-testid="edit-page-preview-toggle"
    class="text-sm border rounded px-3 py-1 hover:bg-gray-50"
    @click="showPreview = !showPreview"
  >
    {{ showPreview ? "Back to editor" : "Preview" }}
  </button>
</div>
<RichTextEditor v-show="!showPreview" v-model="content" />
<div
  v-if="showPreview"
  data-testid="edit-page-preview"
  class="prose max-w-none border rounded-lg p-4 min-h-[500px] overflow-auto"
  v-html="content"
></div>
```
(`v-show` on the editor keeps the TipTap instance alive across toggles.)

- [ ] **Step 4: Run the view tests**

Run: `npx vitest run src/views/__tests__/EditPageView.test.ts`
Expected: PASS (existing tests may reference the always-on preview — if one asserts `edit-page-preview` exists on mount, update it to click the toggle first).

- [ ] **Step 5: Commit**

```bash
git add frontend/src/views/EditPageView.vue frontend/src/views/__tests__/EditPageView.test.ts
git commit -m "feat: full-width edit page with preview toggle"
```

---

### Task 4: AddPageView full-width layout with preview toggle

**Files:**
- Modify: `frontend/src/views/AddPageView.vue` (template only)
- Test: `frontend/src/views/__tests__/AddPageView.test.ts`

**Interfaces:**
- Consumes: `RichTextEditor` v-model API from Task 2 (unchanged).
- Produces: `data-testid="add-page-preview-toggle"` button; `data-testid="add-page-preview"` pane rendered only when toggled on.

- [ ] **Step 1: Add failing test**

Add to `frontend/src/views/__tests__/AddPageView.test.ts`, following that file's existing mount pattern:
```ts
it("hides the preview until the toggle is clicked", async () => {
  const wrapper = mountAddPageView(); // reuse the file's existing mount helper/pattern
  await wrapper.vm.$nextTick();
  expect(wrapper.find('[data-testid="add-page-preview"]').exists()).toBe(false);
  await wrapper.find('[data-testid="add-page-preview-toggle"]').trigger("click");
  expect(wrapper.find('[data-testid="add-page-preview"]').exists()).toBe(true);
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `npx vitest run src/views/__tests__/AddPageView.test.ts`
Expected: FAIL — `add-page-preview-toggle` not found.

- [ ] **Step 3: Update the template**

In `frontend/src/views/AddPageView.vue`:

Add to the script section:
```ts
const showPreview = ref(false);
```

Change `<main class="p-8 max-w-4xl mx-auto flex flex-col gap-4">` to:
```html
<main class="p-8 max-w-7xl mx-auto flex flex-col gap-4">
```

Replace:
```html
<div class="grid grid-cols-2 gap-4">
  <RichTextEditor v-model="content" />
  <div data-testid="add-page-preview" class="prose max-w-none border rounded p-4 overflow-auto" v-html="content"></div>
</div>
```
with:
```html
<div class="flex items-center justify-between">
  <h2 class="text-lg font-semibold">Content</h2>
  <button
    type="button"
    data-testid="add-page-preview-toggle"
    class="text-sm border rounded px-3 py-1 hover:bg-gray-50"
    @click="showPreview = !showPreview"
  >
    {{ showPreview ? "Back to editor" : "Preview" }}
  </button>
</div>
<RichTextEditor v-show="!showPreview" v-model="content" />
<div
  v-if="showPreview"
  data-testid="add-page-preview"
  class="prose max-w-none border rounded-lg p-4 min-h-[500px] overflow-auto"
  v-html="content"
></div>
```

- [ ] **Step 4: Run the full frontend suite**

Run: `npm test`
Expected: PASS (fix any existing test that asserted the always-on preview, same as Task 3 Step 4).

- [ ] **Step 5: Commit**

```bash
git add frontend/src/views/AddPageView.vue frontend/src/views/__tests__/AddPageView.test.ts
git commit -m "feat: full-width add page with preview toggle"
```

---

### Task 5: Manual end-to-end verification

**Files:** none (verification only)

**Interfaces:**
- Consumes: everything above; dev servers (`poetry run uvicorn app.main:app --reload` in `backend/`, `npm run dev` in `frontend/`).

- [ ] **Step 1: Verify in the browser**

On `http://localhost:5173/admin/pages/99/edit` (logged in as admin):
1. Editor spans full width with the grouped toolbar; editing surface ≥500px tall.
2. Upload an image via 🖼 Image — it appears in the editor (not broken) and its URL returns 200.
3. Insert a 3×3 table; contextual row/column controls appear when the cursor is inside it.
4. Embed a YouTube URL via ▶ Video.
5. Toggle Preview — rendered content matches; toggle back — editor state preserved.
6. Save Draft, then confirm the draft content round-trips (reload the edit page).

- [ ] **Step 2: Verify sanitized output**

After publishing (or via the preview), confirm the public page renders the image, table, and video (server sanitizer allows `img[src|alt|title]`, tables, and YouTube iframes — already verified during design).
