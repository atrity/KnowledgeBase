<script setup lang="ts">
defineOptions({ name: "EditPageModal" });
import { ref, onMounted } from "vue";
import RichTextEditor from "./RichTextEditor.vue";
import { useEditorStore } from "../stores/editor";

const props = defineProps<{ page: { id: number; title: string; status: string } }>();
const emit = defineEmits<{ (e: "close"): void; (e: "updated"): void }>();

const editorStore = useEditorStore();
const content = ref("");
const loading = ref(true);
const error = ref("");
const isPendingReview = ref(false);

const ACTIVE_DRAFT_STATUSES = ["draft", "pending_review", "rejected"];

onMounted(async () => {
  try {
    const versions = await editorStore.fetchVersions(props.page.id);
    const activeDraft = versions.find((v: any) => ACTIVE_DRAFT_STATUSES.includes(v.status));
    if (activeDraft) {
      content.value = activeDraft.content_html;
      isPendingReview.value = activeDraft.status === "pending_review";
    } else {
      const newDraft = await editorStore.createDraftFromPublished(props.page.id);
      content.value = newDraft.content_html;
    }
  } catch (err) {
    error.value = "Failed to load page content.";
  } finally {
    loading.value = false;
  }
});

async function handleSaveDraft() {
  if (isPendingReview.value) return;
  error.value = "";
  try {
    await editorStore.updateDraft(props.page.id, content.value);
    emit("updated");
    emit("close");
  } catch (err) {
    error.value = "Failed to save draft.";
  }
}

async function handleSubmitForReview() {
  if (isPendingReview.value) return;
  error.value = "";
  try {
    await editorStore.updateDraft(props.page.id, content.value);
    await editorStore.submitForReview(props.page.id);
    emit("updated");
    emit("close");
  } catch (err) {
    error.value = "Failed to submit for review.";
  }
}
</script>

<template>
  <div class="fixed inset-0 bg-black/40 flex items-center justify-center z-50">
    <div class="bg-white rounded-lg p-6 max-w-2xl w-full max-h-[90vh] overflow-auto flex flex-col gap-4">
      <h2 class="text-xl font-bold">Edit: {{ page.title }}</h2>
      <p v-if="loading">Loading...</p>
      <template v-else>
        <p v-if="isPendingReview" data-testid="edit-page-pending-review-notice" class="text-amber-700">
          This page is awaiting review and cannot be edited until the review is complete.
        </p>
        <div class="grid grid-cols-2 gap-4">
          <RichTextEditor v-model="content" />
          <div data-testid="edit-page-preview" class="prose max-w-none border rounded p-4 overflow-auto" v-html="content"></div>
        </div>
        <p v-if="error" class="text-red-700">{{ error }}</p>
        <div class="flex gap-2 justify-end">
          <button type="button" data-testid="edit-page-cancel" class="bg-gray-200 rounded px-4 py-2" @click="emit('close')">
            Cancel
          </button>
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
    </div>
  </div>
</template>
