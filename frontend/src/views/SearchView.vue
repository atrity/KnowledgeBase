<script setup lang="ts">
import { ref } from "vue";
import { useSearchStore } from "../stores/search";

const query = ref("");
const searchStore = useSearchStore();

function handleSearch() {
  searchStore.search(query.value);
}
</script>

<template>
  <main class="p-8 max-w-2xl mx-auto">
    <h1 class="text-2xl font-bold mb-4">Search</h1>
    <form class="flex gap-2 mb-6" @submit.prevent="handleSearch">
      <input v-model="query" type="search" placeholder="Search pages..." class="border rounded px-3 py-2 flex-1" />
      <button type="submit" class="bg-blue-600 text-white rounded px-4 py-2">Search</button>
    </form>
    <ul class="flex flex-col gap-2">
      <li v-for="result in searchStore.results" :key="result.id">
        <router-link :to="`/pages/${result.slug}`" class="text-blue-600 hover:underline">
          {{ result.title }}
        </router-link>
      </li>
    </ul>
    <p v-if="searchStore.query && searchStore.results.length === 0" class="text-gray-600">
      No results found for "{{ searchStore.query }}".
    </p>
  </main>
</template>
