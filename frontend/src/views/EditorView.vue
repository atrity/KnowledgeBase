<script setup lang="ts">
import { onMounted, computed } from "vue";
import { usePagesStore } from "../stores/pages";

const pagesStore = usePagesStore();

onMounted(() => {
  pagesStore.fetchMyPages();
  pagesStore.fetchAllPages();
});

interface PageRow {
  id: number;
  slug: string;
  title: string;
  parent_id?: number | null;
  status?: string;
}

const pageRows = computed<PageRow[]>(() => pagesStore.myPages);
</script>

<template>
  <main class="p-8 max-w-4xl mx-auto flex flex-col gap-4">
    <div class="flex justify-between items-center mb-4">
      <h1 class="text-2xl font-bold">My Pages</h1>
      <router-link to="/editor/new" data-testid="editor-pages-add" class="bg-blue-600 text-white rounded px-4 py-2">
        Add Page
      </router-link>
    </div>
    <div class="border rounded divide-y">
      <div
        v-for="row in pageRows"
        :key="row.id"
        :data-testid="`editor-page-row-${row.id}`"
        class="flex justify-between items-center px-4 py-2"
      >
        <span>{{ row.title }}</span>
        <div class="flex items-center gap-3">
          <span :data-testid="`editor-page-status-${row.id}`" class="text-xs uppercase text-gray-500">{{ row.status }}</span>
          <router-link
            :to="`/editor/${row.id}/edit`"
            :data-testid="`editor-page-edit-${row.id}`"
            class="text-blue-600 text-sm"
          >
            Edit
          </router-link>
        </div>
      </div>
      <p v-if="pageRows.length === 0" class="px-4 py-3 text-gray-600">You haven't created any pages yet.</p>
    </div>
  </main>
</template>
