<script setup lang="ts">
defineOptions({ name: "AddPageView" });
import { ref, onMounted, computed } from "vue";
import { useRoute, useRouter } from "vue-router";
import RichTextEditor from "../components/RichTextEditor.vue";
import ParentPageCombobox from "../components/ParentPageCombobox.vue";
import { useEditorStore } from "../stores/editor";
import { usePagesStore } from "../stores/pages";

const route = useRoute();
const router = useRouter();
const backTo = computed(() => route.meta.backTo as string);

const editorStore = useEditorStore();
const pagesStore = usePagesStore();

const title = ref("");
const slug = ref("");
const slugTouched = ref(false);
const parentId = ref<number | null>(null);
const metaTitle = ref("");
const metaDescription = ref("");
const content = ref("<p>Start writing...</p>");
const error = ref("");
const showPreview = ref(false);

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

onMounted(() => {
  pagesStore.fetchAllPages();
});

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
    router.push(backTo.value);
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
    router.push(backTo.value);
  } catch (err) {
    error.value = "Failed to create and submit page.";
  }
}
</script>

<template>
  <main class="p-8 max-w-7xl mx-auto flex flex-col gap-4">
    <router-link :to="backTo" class="text-sm text-blue-600">← Back</router-link>
    <h1 class="text-2xl font-bold">Add Page</h1>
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
    <ParentPageCombobox v-model="parentId" :pages="pagesStore.allPages" />
    <input v-model="metaTitle" placeholder="SEO title (optional)" class="border rounded px-3 py-2" />
    <textarea v-model="metaDescription" placeholder="SEO description (optional)" class="border rounded px-3 py-2"></textarea>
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
    <p v-if="error" class="text-red-700">{{ error }}</p>
    <div class="flex gap-2 justify-end">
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
  </main>
</template>
