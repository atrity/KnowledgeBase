<script setup lang="ts">
import { usePagesStore } from "../../stores/pages";
import { usePageLink } from "../useThemeLinks";
import ShiLayout from "./ShiLayout.vue";

const pagesStore = usePagesStore();
const pageLink = usePageLink();
</script>

<template>
  <ShiLayout>
    <h1 class="text-3xl font-bold mb-3">Welcome 👋</h1>
    <p class="text-gray-600 mb-8">Use the sidebar to browse the documentation, or jump into a topic below.</p>
    <div class="flex flex-col gap-3">
      <router-link
        v-for="{ page, articleCount } in pagesStore.categories"
        :key="page.id"
        :to="pageLink(page.slug)"
        data-testid="shi-home-category"
        class="block border rounded-lg p-4 hover:border-blue-600 hover:shadow-sm transition"
      >
        <h3 class="font-semibold text-blue-700">{{ page.title }}</h3>
        <p v-if="page.meta_description" class="text-sm text-gray-600 mt-1">{{ page.meta_description }}</p>
        <span class="text-xs text-gray-500">{{ articleCount }} article(s)</span>
      </router-link>
    </div>
  </ShiLayout>
</template>
