<script setup lang="ts">
import { computed, onMounted, ref, watch } from "vue";
import { usePagesStore } from "../../stores/pages";
import { usePageLink } from "../useThemeLinks";
import { useAuthStore } from "../../stores/auth";

const props = defineProps<{ activePageId?: number | null }>();
const pagesStore = usePagesStore();
const auth = useAuthStore();
const pageLink = usePageLink();
const expanded = ref<Set<number>>(new Set());

onMounted(() => {
  if (pagesStore.tree.length === 0) {
    pagesStore.fetchTree();
  }
});

const categories = computed(() => pagesStore.tree.filter((p) => p.parent_id == null));
function childrenOf(id: number) {
  return pagesStore.tree.filter((p) => p.parent_id === id);
}

function toggle(id: number) {
  const next = new Set(expanded.value);
  if (next.has(id)) {
    next.delete(id);
  } else {
    next.add(id);
  }
  expanded.value = next;
}

watch(
  [() => props.activePageId, () => pagesStore.tree],
  ([activeId]) => {
    if (activeId == null) return;
    const active = pagesStore.tree.find((p) => p.id === activeId);
    if (active?.parent_id != null) {
      expanded.value = new Set(expanded.value).add(active.parent_id);
    }
  },
  { immediate: true },
);
</script>

<template>
  <div class="min-h-screen bg-white flex flex-col">
    <header class="border-b px-6 py-3 flex items-center gap-6">
      <router-link to="/" class="font-bold">Knowledge Base</router-link>
      <div class="flex-1"></div>
      <router-link
        to="/search"
        class="text-sm text-gray-500 border rounded-md px-3 py-1.5 hover:border-gray-400"
      >
        Search docs…
      </router-link>
      <router-link v-if="!auth.isAuthenticated" to="/login" class="text-sm text-gray-500 hover:text-gray-900">
        Log in
      </router-link>
    </header>
    <div class="flex flex-1">
      <aside class="w-72 shrink-0 border-r px-4 py-6 text-sm hidden md:block">
        <nav class="flex flex-col gap-1">
          <div v-for="category in categories" :key="category.id">
            <div class="flex items-center">
              <router-link
                :to="pageLink(category.slug)"
                :data-testid="`shi-sidebar-category-${category.id}`"
                class="flex-1 px-2 py-1.5 rounded hover:bg-gray-100 font-medium"
                :class="{ 'bg-blue-50 text-blue-700': category.id === activePageId }"
              >
                {{ category.title }}
              </router-link>
              <button
                v-if="childrenOf(category.id).length"
                type="button"
                :data-testid="`shi-sidebar-toggle-${category.id}`"
                class="px-2 py-1 text-gray-400 hover:text-gray-700"
                @click="toggle(category.id)"
              >
                {{ expanded.has(category.id) ? "▾" : "▸" }}
              </button>
            </div>
            <div v-if="expanded.has(category.id)" class="ml-3 border-l pl-2 flex flex-col">
              <router-link
                v-for="child in childrenOf(category.id)"
                :key="child.id"
                :to="pageLink(child.slug)"
                :data-testid="`shi-sidebar-link-${child.id}`"
                class="px-2 py-1.5 rounded hover:bg-gray-100 text-gray-600"
                :class="{ 'bg-blue-50 text-blue-700': child.id === activePageId }"
              >
                {{ child.title }}
              </router-link>
            </div>
          </div>
        </nav>
      </aside>
      <main class="flex-1 min-w-0 px-8 py-10 max-w-3xl">
        <slot />
      </main>
    </div>
  </div>
</template>
