<script setup lang="ts">
import { computed } from "vue";
import { usePublicPage } from "../usePublicPage";
import { usePageLink } from "../useThemeLinks";
import { formatDateTime } from "../../utils/dateFormat";
import PageRating from "../../components/PageRating.vue";
import ShiLayout from "./ShiLayout.vue";

const { pagesStore, childPages, isCategory } = usePublicPage();
const pageLink = usePageLink();

const updatedAt = computed(() => {
  const version = pagesStore.current?.version;
  const stamp = version?.reviewed_at || version?.created_at;
  return stamp ? formatDateTime(stamp) : null;
});

const siblings = computed(() => {
  const current = pagesStore.current;
  if (!current) return [];
  const me = pagesStore.tree.find((p) => p.id === current.page.id);
  if (!me) return [];
  return pagesStore.tree.filter((p) => p.parent_id === me.parent_id);
});
const myIndex = computed(() => siblings.value.findIndex((p) => p.id === pagesStore.current?.page.id));
const prevPage = computed(() => (myIndex.value > 0 ? siblings.value[myIndex.value - 1] : null));
const nextPage = computed(() =>
  myIndex.value >= 0 && myIndex.value < siblings.value.length - 1 ? siblings.value[myIndex.value + 1] : null,
);
</script>

<template>
  <ShiLayout :active-page-id="pagesStore.current?.page.id ?? null">
    <template v-if="pagesStore.current">
      <h1 class="text-3xl font-bold mb-2">{{ pagesStore.current.page.title }}</h1>
      <p v-if="updatedAt" data-testid="shi-updated-at" class="text-xs text-gray-400 mb-8">Updated {{ updatedAt }}</p>
      <div v-if="isCategory" class="flex flex-col gap-3">
        <router-link
          v-for="child in childPages"
          :key="child.id"
          :to="pageLink(child.slug)"
          class="block border rounded-lg p-4 hover:border-blue-600 hover:shadow-sm transition"
        >
          <h3 class="font-semibold text-blue-700">{{ child.title }}</h3>
          <p v-if="child.meta_description" class="text-sm text-gray-600 mt-1">{{ child.meta_description }}</p>
        </router-link>
      </div>
      <template v-else>
        <div class="prose max-w-none" v-html="pagesStore.current.version.content_html"></div>
        <PageRating :slug="pagesStore.current.page.slug" />
        <nav class="mt-10 pt-6 border-t flex justify-between text-sm">
          <router-link v-if="prevPage" :to="pageLink(prevPage.slug)" data-testid="shi-prev" class="text-blue-700 hover:underline">
            ← {{ prevPage.title }}
          </router-link>
          <span v-else></span>
          <router-link v-if="nextPage" :to="pageLink(nextPage.slug)" data-testid="shi-next" class="text-blue-700 hover:underline">
            {{ nextPage.title }} →
          </router-link>
        </nav>
      </template>
    </template>
  </ShiLayout>
</template>
