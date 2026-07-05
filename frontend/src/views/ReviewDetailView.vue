<script setup lang="ts">
import { ref, onMounted } from "vue";
import { useRoute, useRouter } from "vue-router";
import RichTextEditor from "../components/RichTextEditor.vue";
import { useReviewStore } from "../stores/review";
import type { PendingVersion } from "../stores/review";

const route = useRoute();
const router = useRouter();
const reviewStore = useReviewStore();

const versionId = Number(route.params.versionId);
const version = ref<PendingVersion | null>(null);
const content = ref("");
const comment = ref("");
const loading = ref(true);
const error = ref("");

onMounted(async () => {
  try {
    version.value = await reviewStore.fetchVersion(versionId);
    content.value = version.value.content_html;
  } catch (err) {
    error.value = "Could not load this submission. It may have already been reviewed.";
  } finally {
    loading.value = false;
  }
});

async function handleReject() {
  await reviewStore.reject(versionId, comment.value);
  router.push("/review");
}

async function handleEditReject() {
  await reviewStore.editReject(versionId, content.value, comment.value);
  router.push("/review");
}

async function handleEditPublish() {
  await reviewStore.editPublish(versionId, content.value);
  router.push("/review");
}
</script>

<template>
  <main class="p-8 max-w-6xl mx-auto flex flex-col gap-4">
    <router-link to="/review" class="text-sm text-blue-600">← Back to queue</router-link>
    <p v-if="loading">Loading...</p>
    <p v-else-if="error" data-testid="review-detail-error" class="text-red-700">{{ error }}</p>
    <template v-else-if="version">
      <h1 class="text-2xl font-bold">{{ version.page_title }}</h1>
      <p class="text-sm text-gray-600">
        Submitted by {{ version.author_email }}
      </p>
      <div class="grid grid-cols-2 gap-4">
        <div data-testid="review-detail-editor">
          <RichTextEditor v-model="content" />
        </div>
        <div data-testid="review-detail-preview" class="prose max-w-none border rounded p-4" v-html="content"></div>
      </div>
      <textarea
        data-testid="review-detail-comment"
        v-model="comment"
        placeholder="Reviewer comment (required for reject)"
        class="border rounded px-3 py-2"
      ></textarea>
      <div class="flex gap-2">
        <button type="button" data-testid="review-detail-reject" class="bg-red-600 text-white rounded px-4 py-2" @click="handleReject">
          Reject
        </button>
        <button
          type="button"
          data-testid="review-detail-edit-reject"
          class="bg-orange-600 text-white rounded px-4 py-2"
          @click="handleEditReject"
        >
          Edit + Reject
        </button>
        <button
          type="button"
          data-testid="review-detail-edit-publish"
          class="bg-green-600 text-white rounded px-4 py-2"
          @click="handleEditPublish"
        >
          Edit + Publish
        </button>
      </div>
    </template>
  </main>
</template>
