<script setup lang="ts">
import { onMounted } from "vue";
import { usePagesStore } from "../../stores/pages";
import { usePageLink } from "../useThemeLinks";
import KlevuHeader from "./KlevuHeader.vue";

const pagesStore = usePagesStore();
const pageLink = usePageLink();
onMounted(() => pagesStore.fetchTree());
</script>

<template>
  <div class="min-h-screen bg-white">
    <KlevuHeader />
    <section class="bg-slate-50 border-b">
      <div class="max-w-6xl mx-auto px-6 py-16 text-center">
        <h1 class="text-4xl font-bold mb-3">Build, Learn &amp; Get Support</h1>
        <p class="text-gray-600">Browse our documentation by topic.</p>
      </div>
    </section>
    <main class="max-w-6xl mx-auto px-6 py-12">
      <div class="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
        <router-link
          v-for="{ page, articleCount } in pagesStore.categories"
          :key="page.id"
          :to="pageLink(page.slug)"
          data-testid="klevu-category-card"
          class="block border rounded-xl p-6 hover:shadow-md hover:border-slate-400 transition"
        >
          <div class="w-10 h-10 rounded-lg bg-slate-900 text-white flex items-center justify-center font-bold mb-4">
            {{ page.title.charAt(0) }}
          </div>
          <h3 class="font-semibold text-lg mb-1">{{ page.title }}</h3>
          <p v-if="page.meta_description" class="text-sm text-gray-600 mb-3">{{ page.meta_description }}</p>
          <span class="text-sm font-medium text-blue-700">
            {{ articleCount === 1 ? "View 1 article →" : `View all articles (${articleCount}) →` }}
          </span>
        </router-link>
      </div>
    </main>
    <footer class="border-t py-6 text-center text-xs text-gray-500">© Knowledge Base. All rights reserved.</footer>
  </div>
</template>
