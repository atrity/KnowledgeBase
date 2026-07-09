<script setup lang="ts">
defineOptions({ name: "ClassicPage" });
import { onMounted, watch, computed, ref } from "vue";
import { useRoute } from "vue-router";
import { usePagesStore } from "../../stores/pages";
import { buildBreadcrumb } from "../../utils/breadcrumb";
import PublicHero from "../../components/PublicHero.vue";
import VersionHistory from "../../components/VersionHistory.vue";

const route = useRoute();
const pagesStore = usePagesStore();
const versions = ref<any[]>([]);
const submittedRating = ref<number | null>(null);

async function rate(score: number) {
  await pagesStore.submitRating(route.params.slug as string, score);
  submittedRating.value = score;
}

function loadPage() {
  pagesStore.fetchBySlug(route.params.slug as string);
  if (pagesStore.tree.length === 0) {
    pagesStore.fetchTree();
  }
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

const treeNode = computed(() => pagesStore.tree.find((p) => p.id === pagesStore.current?.page.id) ?? null);
const breadcrumb = computed(() => (treeNode.value ? buildBreadcrumb(pagesStore.tree, treeNode.value) : []));
const childPages = computed(() =>
  pagesStore.current ? pagesStore.tree.filter((p) => p.parent_id === pagesStore.current!.page.id) : [],
);
const isCategory = computed(() => childPages.value.length > 0);

async function loadVersionHistory() {
  if (pagesStore.current?.page.id) {
    versions.value = await pagesStore.fetchPublicVersionHistory(pagesStore.current.page.id);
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
  <div>
    <PublicHero />
    <main v-if="pagesStore.current" class="max-w-3xl mx-auto px-6 py-10">
      <meta v-if="pageDescription" name="description" :content="pageDescription" />
      <nav class="text-sm text-gray-500 mb-6 flex flex-wrap gap-1">
        <router-link to="/" class="hover:underline">Homepage</router-link>
        <template v-for="crumb in breadcrumb" :key="crumb.id">
          <span>→</span>
          <router-link :to="`/pages/${crumb.slug}`" class="hover:underline">{{ crumb.title }}</router-link>
        </template>
      </nav>

      <h1 class="text-2xl font-bold mb-2">{{ pagesStore.current.page.title }}</h1>
      <p v-if="pageDescription" class="text-gray-600 mb-8">{{ pageDescription }}</p>

      <div v-if="isCategory" class="flex flex-col gap-3">
        <router-link
          v-for="child in childPages"
          :key="child.id"
          :to="`/pages/${child.slug}`"
          class="block border rounded-lg p-4 hover:border-blue-600 hover:shadow-sm transition"
        >
          <h3 class="font-semibold text-blue-600">{{ child.title }}</h3>
          <p v-if="child.meta_description" class="text-sm text-gray-600 mt-1">{{ child.meta_description }}</p>
        </router-link>
      </div>

      <template v-else>
        <div class="prose max-w-none" v-html="pagesStore.current.version.content_html"></div>

        <section class="mt-12 pt-8 border-t text-center">
          <p class="text-sm font-semibold text-gray-500 uppercase tracking-wide mb-4">Did this answer your question?</p>
          <div class="flex justify-center gap-2">
            <button
              v-for="n in 5"
              :key="n"
              type="button"
              :data-testid="`rating-star-${n}`"
              class="text-2xl"
              :class="submittedRating !== null && n <= submittedRating ? 'text-yellow-400' : 'text-gray-300'"
              @click="rate(n)"
            >
              ★
            </button>
          </div>
          <p v-if="submittedRating !== null" data-testid="rating-thanks" class="mt-2 text-sm text-gray-500">
            Thanks for your feedback!
          </p>
        </section>

        <div class="mt-8">
          <button type="button" class="text-sm text-gray-600 underline" @click="loadVersionHistory">
            Show version history
          </button>
          <VersionHistory v-if="versions.length" :versions="versions" @rollback="handleRollback" />
        </div>
      </template>
    </main>
  </div>
</template>
