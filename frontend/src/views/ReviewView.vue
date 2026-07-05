<script setup lang="ts">
import { onMounted } from "vue";
import { useReviewStore } from "../stores/review";
import { formatDateTime } from "../utils/dateFormat";

const reviewStore = useReviewStore();

onMounted(() => reviewStore.fetchQueue());
</script>

<template>
  <main class="p-8 max-w-3xl mx-auto flex flex-col gap-4">
    <h1 class="text-2xl font-bold">Review Queue</h1>
    <div class="border rounded divide-y">
      <div
        v-for="version in reviewStore.queue"
        :key="version.id"
        :data-testid="`review-row-${version.id}`"
        class="flex justify-between items-center px-4 py-3"
      >
        <div>
          <p class="font-semibold">{{ version.page_title }}</p>
          <p class="text-sm text-gray-600">
            {{ version.author_email }} — {{ version.submitted_at ? formatDateTime(version.submitted_at) : "—" }}
          </p>
        </div>
        <router-link
          :data-testid="`review-action-${version.id}`"
          :to="`/review/${version.id}`"
          class="text-blue-600 text-sm font-semibold"
        >
          Action
        </router-link>
      </div>
    </div>
    <p v-if="reviewStore.queue.length === 0" class="text-gray-600">No pending submissions.</p>
  </main>
</template>
