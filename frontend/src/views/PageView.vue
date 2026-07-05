<script setup lang="ts">
import { onMounted, watch, computed } from "vue";
import { useRoute } from "vue-router";
import { usePagesStore } from "../stores/pages";

const route = useRoute();
const pagesStore = usePagesStore();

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
    </template>
  </main>
</template>
