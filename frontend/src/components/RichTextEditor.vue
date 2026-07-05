<script setup lang="ts">
import { onBeforeUnmount, watch } from "vue";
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

async function insertImage() {
  const input = document.createElement("input");
  input.type = "file";
  input.accept = "image/*";
  input.onchange = async () => {
    const file = input.files?.[0];
    if (!file) return;
    const formData = new FormData();
    formData.append("file", file);
    const response = await apiClient.post("/uploads/image", formData);
    editor.value?.chain().focus().setImage({ src: response.data.url }).run();
  };
  input.click();
}

function insertVideo() {
  const url = window.prompt("YouTube/Vimeo URL:");
  if (url) {
    editor.value?.chain().focus().setYoutubeVideo({ src: url }).run();
  }
}

function insertTable() {
  editor.value?.chain().focus().insertTable({ rows: 2, cols: 2, withHeaderRow: true }).run();
}
</script>

<template>
  <div class="border rounded">
    <div class="flex gap-2 border-b p-2">
      <button data-testid="toolbar-bold" type="button" class="font-bold px-2" @click="editor?.chain().focus().toggleBold().run()">B</button>
      <button type="button" class="italic px-2" @click="editor?.chain().focus().toggleItalic().run()">I</button>
      <button type="button" class="px-2" @click="insertImage">Image</button>
      <button type="button" class="px-2" @click="insertVideo">Video</button>
      <button type="button" class="px-2" @click="insertTable">Table</button>
    </div>
    <editor-content :editor="editor" class="prose p-4 min-h-[200px]" />
  </div>
</template>
