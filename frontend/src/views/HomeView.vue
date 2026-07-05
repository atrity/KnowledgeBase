<script setup lang="ts">
import { onMounted } from "vue";
import { usePagesStore } from "../stores/pages";

const pagesStore = usePagesStore();
onMounted(() => pagesStore.fetchTree());
</script>

<template>
  <main class="p-8">
    <h1 class="text-2xl font-bold mb-4">Knowledge Base</h1>
    <ul class="flex flex-col gap-2">
      <li v-for="page in pagesStore.tree" :key="page.id">
        <router-link :to="`/pages/${page.slug}`" class="text-blue-600 hover:underline">
          {{ page.title }}
        </router-link>
      </li>
    </ul>
  </main>
</template>
