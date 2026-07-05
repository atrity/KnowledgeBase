<script setup lang="ts">
import { onMounted, watch, computed, ref } from "vue";
import { useRoute } from "vue-router";
import { usePagesStore } from "../stores/pages";
import VersionHistory from "../components/VersionHistory.vue";

const route = useRoute();
const pagesStore = usePagesStore();
const versions = ref<any[]>([]);

function loadPage() {
  pagesStore.fetchBySlug(route.params.slug as string);
}

onMounted(loadPage);
watch(() => route.params.slug, loadPage);

const pageTitle = computed(
  () => pagesStore.current?.page.meta_title || pagesStore.current?.page.title || "Knowledge Base",
);
const pageDescription = computed(() => pagesStore.current?.page.meta_description || "");

watch(pageTitle, (title) => {
  document.title = title;
});

async function loadVersionHistory() {
  if (pagesStore.current?.page.id) {
    versions.value = await pagesStore.fetchVersionHistory(pagesStore.current.page.id);
  }
}

async function handleRollback(versionId: number) {
  if (pagesStore.current?.page.id) {
    await pagesStore.rollback(pagesStore.current.page.id, versionId);
    await loadVersionHistory();
    loadPage();
  }
}
</script>

<template>
  <main class="p-8 max-w-2xl mx-auto">
    <template v-if="pagesStore.current">
      <meta v-if="pageDescription" name="description" :content="pageDescription" />
      <h1 class="text-2xl font-bold mb-4">{{ pagesStore.current.page.title }}</h1>
      <div class="prose" v-html="pagesStore.current.version.content_html"></div>
      <div class="mt-8 flex gap-2 items-center">
        <span class="text-sm text-gray-600">Rate this page:</span>
        <button
          v-for="n in 5"
          :key="n"
          class="text-xl"
          @click="pagesStore.submitRating(route.params.slug as string, n)"
        >
          ★
        </button>
      </div>
      <div class="mt-8">
        <button type="button" class="text-sm text-gray-600 underline" @click="loadVersionHistory">
          Show version history
        </button>
        <VersionHistory v-if="versions.length" :versions="versions" @rollback="handleRollback" />
      </div>
    </template>
  </main>
</template>
