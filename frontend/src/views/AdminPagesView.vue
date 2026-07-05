<script setup lang="ts">
import { onMounted, ref, computed } from "vue";
import { useAdminStore } from "../stores/admin";
import { usePagesStore } from "../stores/pages";
import AddPageModal from "../components/AddPageModal.vue";
import EditPageModal from "../components/EditPageModal.vue";

const adminStore = useAdminStore();
const pagesStore = usePagesStore();

const showAddModal = ref(false);
const editingPage = ref<{ id: number; title: string; status: string } | null>(null);

onMounted(() => {
  adminStore.fetchPageMetrics();
  pagesStore.fetchAllPages();
});

interface PageRow {
  id: number;
  slug: string;
  title: string;
  parent_id?: number | null;
  status?: string;
  depth: number;
}

const pageRows = computed<PageRow[]>(() => {
  const byId = new Map(pagesStore.allPages.map((p) => [p.id, p]));
  function depthOf(page: (typeof pagesStore.allPages)[number]): number {
    let depth = 0;
    let current = page;
    const seen = new Set<number>();
    while (current.parent_id != null && !seen.has(current.id)) {
      seen.add(current.id);
      const parent = byId.get(current.parent_id);
      if (!parent) break;
      current = parent;
      depth += 1;
    }
    return depth;
  }
  return pagesStore.allPages
    .map((page) => ({ ...page, depth: depthOf(page) }))
    .sort((a, b) => a.depth - b.depth);
});

function openEdit(page: PageRow) {
  editingPage.value = { id: page.id, title: page.title, status: page.status ?? "no_content" };
}

function onPageChanged() {
  pagesStore.fetchAllPages();
}
</script>

<template>
  <main class="p-8 max-w-4xl mx-auto flex flex-col gap-8">
    <section>
      <div class="flex justify-between items-center mb-4">
        <h1 class="text-2xl font-bold">Pages</h1>
        <button
          type="button"
          data-testid="admin-pages-add"
          class="bg-blue-600 text-white rounded px-4 py-2"
          @click="showAddModal = true"
        >
          Add Page
        </button>
      </div>
      <div class="border rounded divide-y">
        <div
          v-for="row in pageRows"
          :key="row.id"
          :data-testid="`admin-page-row-${row.id}`"
          class="flex justify-between items-center px-4 py-2"
        >
          <span>{{ "— ".repeat(row.depth) }}{{ row.title }}</span>
          <div class="flex items-center gap-3">
            <span :data-testid="`admin-page-status-${row.id}`" class="text-xs uppercase text-gray-500">{{ row.status }}</span>
            <button
              type="button"
              :data-testid="`admin-page-edit-${row.id}`"
              class="text-blue-600 text-sm"
              @click="openEdit(row)"
            >
              Edit
            </button>
          </div>
        </div>
      </div>
    </section>

    <section>
      <h2 class="text-2xl font-bold mb-4">Page Metrics</h2>
      <table class="w-full text-left border-collapse">
        <thead>
          <tr class="border-b">
            <th class="py-2">Page</th>
            <th>Views</th>
            <th>Avg Rating</th>
            <th>Rating Count</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="metric in adminStore.pageMetrics" :key="metric.slug" class="border-b">
            <td class="py-2">{{ metric.title }}</td>
            <td>{{ metric.view_count }}</td>
            <td>{{ metric.average_rating?.toFixed(1) ?? "-" }}</td>
            <td>{{ metric.rating_count }}</td>
          </tr>
        </tbody>
      </table>
    </section>

    <AddPageModal
      v-if="showAddModal"
      :pages="pagesStore.allPages"
      @close="showAddModal = false"
      @created="onPageChanged"
    />
    <EditPageModal
      v-if="editingPage"
      :page="editingPage"
      @close="editingPage = null"
      @updated="onPageChanged"
    />
  </main>
</template>
