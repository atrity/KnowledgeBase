<script setup lang="ts">
import { onMounted, watch } from "vue";
import { useRoute } from "vue-router";
import { useSearchStore } from "../stores/search";
import PublicHero from "../components/PublicHero.vue";

const route = useRoute();
const searchStore = useSearchStore();

function runSearch() {
  const q = (route.query.q as string) || "";
  if (q) {
    searchStore.search(q);
  }
}

onMounted(runSearch);
watch(() => route.query.q, runSearch);
</script>

<template>
  <div>
    <PublicHero />
    <main class="max-w-3xl mx-auto px-6 py-10">
      <h1 class="text-lg font-semibold text-gray-500 mb-4">
        {{ searchStore.query ? `Results for "${searchStore.query}"` : "Search" }}
      </h1>
      <div class="flex flex-col gap-3">
        <router-link
          v-for="result in searchStore.results"
          :key="result.id"
          :to="`/pages/${result.slug}`"
          class="block border rounded-lg p-4 hover:border-blue-600 hover:shadow-sm transition"
        >
          <h3 class="font-semibold text-blue-600">{{ result.title }}</h3>
          <p v-if="result.meta_description" class="text-sm text-gray-600 mt-1">{{ result.meta_description }}</p>
        </router-link>
      </div>
      <p v-if="searchStore.query && searchStore.results.length === 0" class="text-gray-600">
        No results found for "{{ searchStore.query }}".
      </p>
    </main>
  </div>
</template>
