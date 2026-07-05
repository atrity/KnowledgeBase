<script setup lang="ts">
import { onMounted, ref } from "vue";
import RichTextEditor from "../components/RichTextEditor.vue";
import { useReviewStore } from "../stores/review";

const reviewStore = useReviewStore();
const editedContent = ref<Record<number, string>>({});
const comments = ref<Record<number, string>>({});

onMounted(() => reviewStore.fetchQueue());

function contentFor(versionId: number, original: string): string {
  return editedContent.value[versionId] ?? original;
}

async function handleReject(versionId: number) {
  await reviewStore.reject(versionId, comments.value[versionId] ?? "");
  await reviewStore.fetchQueue();
}

async function handleEditReject(versionId: number) {
  await reviewStore.editReject(versionId, editedContent.value[versionId], comments.value[versionId] ?? "");
  await reviewStore.fetchQueue();
}

async function handleEditPublish(versionId: number) {
  await reviewStore.editPublish(versionId, editedContent.value[versionId]);
  await reviewStore.fetchQueue();
}
</script>

<template>
  <main class="p-8 max-w-3xl mx-auto flex flex-col gap-8">
    <h1 class="text-2xl font-bold">Review Queue</h1>
    <div v-for="version in reviewStore.queue" :key="version.id" class="border rounded p-4 flex flex-col gap-3">
      <RichTextEditor
        :model-value="contentFor(version.id, version.content_html)"
        @update:model-value="(val) => (editedContent[version.id] = val)"
      />
      <textarea
        v-model="comments[version.id]"
        placeholder="Reviewer comment (required for reject)"
        class="border rounded px-3 py-2"
      ></textarea>
      <div class="flex gap-2">
        <button type="button" class="bg-red-600 text-white rounded px-4 py-2" @click="handleReject(version.id)">
          Reject
        </button>
        <button type="button" class="bg-orange-600 text-white rounded px-4 py-2" @click="handleEditReject(version.id)">
          Edit + Reject
        </button>
        <button type="button" class="bg-green-600 text-white rounded px-4 py-2" @click="handleEditPublish(version.id)">
          Edit + Publish
        </button>
      </div>
    </div>
    <p v-if="reviewStore.queue.length === 0" class="text-gray-600">No pending submissions.</p>
  </main>
</template>
