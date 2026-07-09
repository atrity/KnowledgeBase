import { describe, it, expect, vi, beforeEach } from "vitest";
import { mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { createRouter, createMemoryHistory } from "vue-router";
import KlevuHome from "../klevu/KlevuHome.vue";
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

describe("klevu theme", () => {
  beforeEach(() => setActivePinia(createPinia()));

  it("is registered", () => {
    expect(themeRegistry.klevu).toBeDefined();
  });

  it("renders a card per top-level category", async () => {
    const router = makeRouter();
    const pagesStore = usePagesStore();
    vi.spyOn(pagesStore, "fetchTree").mockImplementation(async () => {
      pagesStore.tree = [
        { id: 1, slug: "guides", title: "Guides", parent_id: null },
        { id: 2, slug: "api", title: "API", parent_id: null },
        { id: 3, slug: "child", title: "Child", parent_id: 1 },
      ];
    });
    await router.push("/");
    await router.isReady();
    const wrapper = mount(KlevuHome, { global: { plugins: [router] } });
    await wrapper.vm.$nextTick();
    await wrapper.vm.$nextTick();
    expect(wrapper.findAll('[data-testid="klevu-category-card"]').length).toBe(2);
  });
});
