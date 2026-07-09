<script setup lang="ts">
defineOptions({ name: "EditPageView" });
import { ref, onMounted } from "vue";
import { useRoute, useRouter } from "vue-router";
import RichTextEditor from "../components/RichTextEditor.vue";
import ParentPageCombobox from "../components/ParentPageCombobox.vue";
import { usePagesStore } from "../stores/pages";
import { useEditorStore } from "../stores/editor";

const route = useRoute();
const router = useRouter();
const pagesStore = usePagesStore();
const editorStore = useEditorStore();

const pageId = Number(route.params.pageId);
const backTo = route.meta.backTo as string;

const title = ref("");
const slug = ref("");
const slugTouched = ref(false);
const parentId = ref<number | null>(null);
const metaTitle = ref("");
const metaDescription = ref("");
const content = ref("");
const loading = ref(true);
const error = ref("");
const isPendingReview = ref(false);
const showPreview = ref(false);

const ACTIVE_DRAFT_STATUSES = ["draft", "pending_review", "rejected"];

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

onMounted(async () => {
  try {
    await pagesStore.fetchAllPages();
    const page = pagesStore.allPages.find((p) => p.id === pageId);
    if (page) {
      title.value = page.title;
      slug.value = page.slug;
      parentId.value = page.parent_id ?? null;
      metaTitle.value = page.meta_title ?? "";
      metaDescription.value = page.meta_description ?? "";
    }

    const versions = await editorStore.fetchVersions(pageId);
    const activeDraft = versions.find((v: any) => ACTIVE_DRAFT_STATUSES.includes(v.status));
    if (activeDraft) {
      content.value = activeDraft.content_html;
      isPendingReview.value = activeDraft.status === "pending_review";
    } else {
      const newDraft = await editorStore.createDraftFromPublished(pageId);
      content.value = newDraft.content_html;
    }
  } catch (err) {
    error.value = "Failed to load page.";
  } finally {
    loading.value = false;
  }
});

async function saveDetails() {
  await editorStore.updatePageDetails(pageId, {
    title: title.value,
    slug: slug.value,
    parent_id: parentId.value,
    meta_title: metaTitle.value || undefined,
    meta_description: metaDescription.value || undefined,
  });
}

async function handleSaveDraft() {
  if (isPendingReview.value) return;
  error.value = "";
  try {
    await saveDetails();
    await editorStore.updateDraft(pageId, content.value);
    router.push(backTo);
  } catch (err) {
    error.value = "Failed to save page.";
  }
}

async function handleSubmitForReview() {
  if (isPendingReview.value) return;
  error.value = "";
  try {
    await saveDetails();
    await editorStore.updateDraft(pageId, content.value);
    await editorStore.submitForReview(pageId);
    router.push(backTo);
  } catch (err) {
    error.value = "Failed to submit page for review.";
  }
}
</script>

<template>
  <main class="p-8 max-w-7xl mx-auto flex flex-col gap-4">
    <router-link :to="backTo" class="text-sm text-blue-600">← Back</router-link>
    <h1 class="text-2xl font-bold">Edit Page</h1>
    <p v-if="loading">Loading...</p>
    <template v-else>
      <p v-if="isPendingReview" data-testid="edit-page-pending-review-notice" class="text-amber-700">
        This page is awaiting review and cannot be edited until the review is complete.
      </p>
      <input
        data-testid="edit-page-title"
        v-model="title"
        placeholder="Title"
        class="border rounded px-3 py-2"
        @input="onTitleInput"
      />
      <input
        data-testid="edit-page-slug"
        v-model="slug"
        placeholder="URL slug"
        class="border rounded px-3 py-2"
        @input="onSlugInput"
      />
      <ParentPageCombobox v-model="parentId" :pages="pagesStore.allPages" />
      <input
        data-testid="edit-page-meta-title"
        v-model="metaTitle"
        placeholder="SEO title (optional)"
        class="border rounded px-3 py-2"
      />
      <textarea
        data-testid="edit-page-meta-description"
        v-model="metaDescription"
        placeholder="SEO description (optional)"
        class="border rounded px-3 py-2"
      ></textarea>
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
      <p v-if="error" class="text-red-700">{{ error }}</p>
      <div class="flex gap-2 justify-end">
        <button
          type="button"
          data-testid="edit-page-save-draft"
          class="bg-gray-200 rounded px-4 py-2 disabled:opacity-50 disabled:cursor-not-allowed"
          :disabled="isPendingReview"
          @click="handleSaveDraft"
        >
          Save Draft
        </button>
        <button
          type="button"
          data-testid="edit-page-submit-review"
          class="bg-blue-600 text-white rounded px-4 py-2 disabled:opacity-50 disabled:cursor-not-allowed"
          :disabled="isPendingReview"
          @click="handleSubmitForReview"
        >
          Submit for Review
        </button>
      </div>
    </template>
  </main>
</template>
