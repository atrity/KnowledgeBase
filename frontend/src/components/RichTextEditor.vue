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
import { marked } from "marked";
import TurndownService from "turndown";
import { apiClient } from "../api/client";
import { VideoNode } from "../editor/VideoNode";
import { VimeoNode } from "../editor/VimeoNode";
import { EmbedNode } from "../editor/EmbedNode";
import { useSettingsStore } from "../stores/settings";

const props = defineProps<{ modelValue: string }>();
const emit = defineEmits<{ (e: "update:modelValue", value: string): void }>();

const settingsStore = useSettingsStore();

const uploading = ref(false);
const uploadError = ref("");

const mode = ref<"rich" | "markdown">("rich");
const markdownText = ref("");
const markdownError = ref("");
let markdownTimer: ReturnType<typeof setTimeout> | undefined;

const turndown = new TurndownService({ headingStyle: "atx", codeBlockStyle: "fenced" });
turndown.keep(["iframe", "table", "img", "video"]);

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
    VideoNode,
    VimeoNode,
    EmbedNode,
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

const showVideoPanel = ref(false);
const videoUrl = ref("");
const videoError = ref("");
const INVALID_URL_MSG = "Please enter a valid URL.";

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
    videoError.value = INVALID_URL_MSG;
    return;
  }
  const host = parsed.hostname.toLowerCase();
  if (host === "youtu.be" || host === "youtube.com" || host.endsWith(".youtube.com")) {
    editor.value?.chain().focus().setYoutubeVideo({ src: url }).run();
  } else if (host === "vimeo.com" || host.endsWith(".vimeo.com")) {
    const match = parsed.pathname.match(/(\d+)/);
    if (match) {
      editor.value?.chain().focus().setVimeoVideo({ src: `https://player.vimeo.com/video/${match[1]}` }).run();
    } else {
      editor.value?.chain().focus().setVideo({ src: url }).run();
    }
  } else if (
    settingsStore.trustedIframeHosts.some(
      (trusted) => host === trusted.toLowerCase() || host.endsWith("." + trusted.toLowerCase()),
    )
  ) {
    editor.value?.chain().focus().setIframeEmbed({ src: url }).run();
  } else {
    editor.value?.chain().focus().setVideo({ src: url }).run();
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

function insertTable() {
  editor.value?.chain().focus().insertTable({ rows: 3, cols: 3, withHeaderRow: true }).run();
}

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

function btnClass(active = false) {
  return [
    "px-2 py-1 rounded text-sm leading-none",
    active ? "bg-blue-100 text-blue-800" : "text-gray-700 hover:bg-gray-100",
  ];
}

defineExpose({ uploadImage, uploadVideo });
</script>

<template>
  <div class="border rounded-lg bg-white">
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
    <div v-if="editor && mode === 'rich'" class="flex flex-wrap items-center gap-1 border-b p-2 sticky top-0 bg-white z-10">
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
      <button type="button" data-testid="toolbar-video" :class="btnClass(showVideoPanel)" title="Insert video" @click="toggleVideoPanel">▶ Video</button>
      <button type="button" data-testid="toolbar-table" :class="btnClass()" title="Insert table" @click="insertTable">⊞ Table</button>
      <span class="w-px h-5 bg-gray-200 mx-1"></span>
      <button type="button" data-testid="toolbar-undo" :class="btnClass()" title="Undo" @click="editor.chain().focus().undo().run()">↺</button>
      <button type="button" data-testid="toolbar-redo" :class="btnClass()" title="Redo" @click="editor.chain().focus().redo().run()">↻</button>
    </div>
    <div v-if="mode === 'rich' && editor?.isActive('table')" class="flex flex-wrap items-center gap-1 border-b p-2 bg-gray-50 text-sm">
      <button type="button" :class="btnClass()" @click="editor!.chain().focus().addRowAfter().run()">+ Row</button>
      <button type="button" :class="btnClass()" @click="editor!.chain().focus().addColumnAfter().run()">+ Column</button>
      <button type="button" :class="btnClass()" @click="editor!.chain().focus().deleteRow().run()">− Row</button>
      <button type="button" :class="btnClass()" @click="editor!.chain().focus().deleteColumn().run()">− Column</button>
      <button type="button" :class="[btnClass(), 'text-red-700']" @click="editor!.chain().focus().deleteTable().run()">Delete table</button>
    </div>
    <div v-if="showVideoPanel && mode === 'rich'" class="flex flex-wrap items-center gap-2 border-b p-2 bg-gray-50 text-sm">
      <input
        v-model="videoUrl"
        data-testid="video-url-input"
        type="url"
        placeholder="YouTube / Vimeo / video URL"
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
    <p v-if="uploadError" data-testid="editor-upload-error" class="text-red-700 text-sm px-4 pt-2">
      {{ uploadError }}
    </p>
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
  </div>
</template>
