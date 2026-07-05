<script setup lang="ts">
defineOptions({ name: "AddPageModal" });
import { ref } from "vue";
import RichTextEditor from "./RichTextEditor.vue";
import ParentPageCombobox from "./ParentPageCombobox.vue";
import { useEditorStore } from "../stores/editor";

interface PageOption {
  id: number;
  slug: string;
  title: string;
  parent_id?: number | null;
}

defineProps<{ pages: PageOption[] }>();
const emit = defineEmits<{ (e: "close"): void; (e: "created"): void }>();

const editorStore = useEditorStore();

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
    emit("created");
    emit("close");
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
    emit("created");
    emit("close");
  } catch (err) {
    error.value = "Failed to create and submit page.";
  }
}
</script>

<template>
  <div class="fixed inset-0 bg-black/40 flex items-center justify-center z-50">
    <div class="bg-white rounded-lg p-6 max-w-2xl w-full max-h-[90vh] overflow-auto flex flex-col gap-4">
      <h2 class="text-xl font-bold">Add Page</h2>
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
      <ParentPageCombobox v-model="parentId" :pages="pages" />
      <input v-model="metaTitle" placeholder="SEO title (optional)" class="border rounded px-3 py-2" />
      <textarea v-model="metaDescription" placeholder="SEO description (optional)" class="border rounded px-3 py-2"></textarea>
      <div class="grid grid-cols-2 gap-4">
        <RichTextEditor v-model="content" />
        <div data-testid="add-page-preview" class="prose max-w-none border rounded p-4 overflow-auto" v-html="content"></div>
      </div>
      <p v-if="error" class="text-red-700">{{ error }}</p>
      <div class="flex gap-2 justify-end">
        <button type="button" data-testid="add-page-cancel" class="bg-gray-200 rounded px-4 py-2" @click="emit('close')">
          Cancel
        </button>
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
    </div>
  </div>
</template>
