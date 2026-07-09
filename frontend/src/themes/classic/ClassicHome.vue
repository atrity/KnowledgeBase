<script setup lang="ts">
defineOptions({ name: "ClassicHome" });
import { onMounted } from "vue";
import { usePagesStore } from "../../stores/pages";
import PublicHero from "../../components/PublicHero.vue";

const pagesStore = usePagesStore();
onMounted(() => pagesStore.fetchTree());
</script>

<template>
  <div>
    <PublicHero greeting="Hello! 👋 How can we help?" />
    <main class="max-w-4xl mx-auto px-6 py-10">
      <h2 class="text-lg font-semibold text-gray-500 mb-4">Categories</h2>
      <div class="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <router-link
          v-for="{ page, articleCount } in pagesStore.categories"
          :key="page.id"
          :to="`/pages/${page.slug}`"
          class="block border rounded-lg p-5 hover:border-blue-600 hover:shadow-sm transition"
        >
          <h3 class="font-semibold text-blue-600 mb-1">{{ page.title }}</h3>
          <p v-if="page.meta_description" class="text-sm text-gray-600 mb-3">{{ page.meta_description }}</p>
          <span class="text-xs text-gray-500">
            {{ articleCount === 1 ? "View 1 article" : `View all articles (${articleCount})` }}
          </span>
        </router-link>
      </div>
    </main>
  </div>
</template>
