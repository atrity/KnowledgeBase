<script setup lang="ts">
import { onMounted, ref, computed } from "vue";
import { usePagesStore } from "../stores/pages";
import AddPageModal from "../components/AddPageModal.vue";
import EditPageModal from "../components/EditPageModal.vue";

const pagesStore = usePagesStore();

const showAddModal = ref(false);
const editingPage = ref<{ id: number; title: string; status: string } | null>(null);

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

function openEdit(page: PageRow) {
  editingPage.value = { id: page.id, title: page.title, status: page.status ?? "no_content" };
}

function onPageChanged() {
  pagesStore.fetchMyPages();
  pagesStore.fetchAllPages();
}
</script>

<template>
  <main class="p-8 max-w-4xl mx-auto flex flex-col gap-4">
    <div class="flex justify-between items-center mb-4">
      <h1 class="text-2xl font-bold">My Pages</h1>
      <button
        type="button"
        data-testid="editor-pages-add"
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
        :data-testid="`editor-page-row-${row.id}`"
        class="flex justify-between items-center px-4 py-2"
      >
        <span>{{ row.title }}</span>
        <div class="flex items-center gap-3">
          <span :data-testid="`editor-page-status-${row.id}`" class="text-xs uppercase text-gray-500">{{ row.status }}</span>
          <button
            type="button"
            :data-testid="`editor-page-edit-${row.id}`"
            class="text-blue-600 text-sm"
            @click="openEdit(row)"
          >
            Edit
          </button>
        </div>
      </div>
      <p v-if="pageRows.length === 0" class="px-4 py-3 text-gray-600">You haven't created any pages yet.</p>
    </div>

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
