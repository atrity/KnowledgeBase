import { computed, onMounted, watch } from "vue";
import { useRoute } from "vue-router";
import { usePagesStore } from "../stores/pages";
import { buildBreadcrumb } from "../utils/breadcrumb";

export function usePublicPage() {
  const route = useRoute();
  const pagesStore = usePagesStore();

  function loadPage() {
    pagesStore.fetchBySlug(route.params.slug as string);
    if (pagesStore.tree.length === 0) {
      pagesStore.fetchTree();
    }
  }

  onMounted(loadPage);
  watch(() => route.params.slug, loadPage);

  const treeNode = computed(
    () => pagesStore.tree.find((p) => p.id === pagesStore.current?.page.id) ?? null,
  );
  const breadcrumb = computed(() =>
    treeNode.value ? buildBreadcrumb(pagesStore.tree, treeNode.value) : [],
  );
  const childPages = computed(() =>
    pagesStore.current ? pagesStore.tree.filter((p) => p.parent_id === pagesStore.current!.page.id) : [],
  );
  const isCategory = computed(() => childPages.value.length > 0);

  return { pagesStore, breadcrumb, childPages, isCategory };
}
