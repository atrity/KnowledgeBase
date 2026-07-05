<script setup lang="ts">
import { ref } from "vue";
import RichTextEditor from "../components/RichTextEditor.vue";
import { useEditorStore } from "../stores/editor";

const slug = ref("");
const title = ref("");
const metaTitle = ref("");
const metaDescription = ref("");
const content = ref("<p>Start writing...</p>");
const status = ref("");
const editorStore = useEditorStore();

async function handleCreate() {
  await editorStore.createPage({
    slug: slug.value,
    title: title.value,
    content_html: content.value,
    meta_title: metaTitle.value || undefined,
    meta_description: metaDescription.value || undefined,
  });
  status.value = "Draft created.";
}

async function handleSubmit() {
  if (!editorStore.currentPageId) return;
  await editorStore.submitForReview(editorStore.currentPageId);
  status.value = "Submitted for review.";
}
</script>

<template>
  <main class="p-8 max-w-3xl mx-auto flex flex-col gap-4">
    <h1 class="text-2xl font-bold">Create Page</h1>
    <input v-model="title" placeholder="Title" class="border rounded px-3 py-2" />
    <input v-model="slug" placeholder="URL slug" class="border rounded px-3 py-2" />
    <input v-model="metaTitle" placeholder="SEO title (optional)" class="border rounded px-3 py-2" />
    <textarea v-model="metaDescription" placeholder="SEO description (optional)" class="border rounded px-3 py-2"></textarea>
    <RichTextEditor v-model="content" />
    <div class="flex gap-2">
      <button type="button" class="bg-gray-200 rounded px-4 py-2" @click="handleCreate">Save Draft</button>
      <button type="button" class="bg-blue-600 text-white rounded px-4 py-2" @click="handleSubmit">Submit for Review</button>
    </div>
    <p v-if="status" class="text-green-700">{{ status }}</p>
  </main>
</template>
