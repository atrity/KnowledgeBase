import { describe, it, expect, vi, beforeEach } from "vitest";
import { mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { createRouter, createMemoryHistory } from "vue-router";
import ShiLayout from "../shi/ShiLayout.vue";
import { usePagesStore } from "../../stores/pages";
import { themeRegistry } from "../registry";

function makeRouter() {
  return createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: "/", component: { template: "<div />" } },
      { path: "/search", component: { template: "<div />" } },
      { path: "/login", component: { template: "<div />" } },
      { path: "/pages/:slug", component: { template: "<div />" } },
    ],
  });
}

const tree = [
  { id: 1, slug: "guides", title: "Guides", parent_id: null },
  { id: 2, slug: "install", title: "Install", parent_id: 1 },
  { id: 3, slug: "api", title: "API", parent_id: null },
];

async function mountLayout(activePageId: number | null = null) {
  const router = makeRouter();
  const pagesStore = usePagesStore();
  vi.spyOn(pagesStore, "fetchTree").mockImplementation(async () => {
    pagesStore.tree = tree as any;
  });
  await router.push("/");
  await router.isReady();
  const wrapper = mount(ShiLayout, {
    props: { activePageId },
    global: { plugins: [router] },
  });
  await wrapper.vm.$nextTick();
  await wrapper.vm.$nextTick();
  return wrapper;
}

describe("shi theme", () => {
  beforeEach(() => setActivePinia(createPinia()));

  it("is registered", () => {
    expect(themeRegistry.shi).toBeDefined();
  });

  it("renders top-level categories collapsed, expands on toggle", async () => {
    const wrapper = await mountLayout();
    expect(wrapper.find('[data-testid="shi-sidebar-link-2"]').exists()).toBe(false);
    await wrapper.find('[data-testid="shi-sidebar-toggle-1"]').trigger("click");
    expect(wrapper.find('[data-testid="shi-sidebar-link-2"]').exists()).toBe(true);
  });

  it("auto-expands the category containing the active page", async () => {
    const wrapper = await mountLayout(2);
    expect(wrapper.find('[data-testid="shi-sidebar-link-2"]').exists()).toBe(true);
  });
});
