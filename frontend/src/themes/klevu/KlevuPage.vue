<script setup lang="ts">
import { usePublicPage } from "../usePublicPage";
import { usePageLink } from "../useThemeLinks";
import PageRating from "../../components/PageRating.vue";
import KlevuHeader from "./KlevuHeader.vue";

const { pagesStore, breadcrumb, childPages, isCategory } = usePublicPage();
const pageLink = usePageLink();
</script>

<template>
  <div class="min-h-screen bg-white">
    <KlevuHeader />
    <main v-if="pagesStore.current" class="max-w-4xl mx-auto px-6 py-10">
      <nav class="text-sm text-gray-500 mb-6 flex flex-wrap gap-1">
        <router-link to="/" class="hover:underline">Home</router-link>
        <template v-for="crumb in breadcrumb" :key="crumb.id">
          <span>/</span>
          <router-link :to="pageLink(crumb.slug)" class="hover:underline">{{ crumb.title }}</router-link>
        </template>
      </nav>
      <h1 class="text-3xl font-bold mb-2">{{ pagesStore.current.page.title }}</h1>
      <p v-if="pagesStore.current.page.meta_description" class="text-gray-600 mb-8">
        {{ pagesStore.current.page.meta_description }}
      </p>
      <div v-if="isCategory" class="grid gap-4 sm:grid-cols-2">
        <router-link
          v-for="child in childPages"
          :key="child.id"
          :to="pageLink(child.slug)"
          class="block border rounded-xl p-5 hover:shadow-md hover:border-slate-400 transition"
        >
          <h3 class="font-semibold text-blue-700">{{ child.title }}</h3>
          <p v-if="child.meta_description" class="text-sm text-gray-600 mt-1">{{ child.meta_description }}</p>
        </router-link>
      </div>
      <template v-else>
        <div class="prose max-w-none" v-html="pagesStore.current.version.content_html"></div>
        <PageRating :slug="pagesStore.current.page.slug" />
      </template>
    </main>
  </div>
</template>
