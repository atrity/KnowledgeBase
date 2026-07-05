import { describe, it, expect, vi, beforeEach } from "vitest";
import { mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { createRouter, createMemoryHistory } from "vue-router";
import PageView from "../PageView.vue";
import { usePagesStore } from "../../stores/pages";

function makeRouter() {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: "/", name: "home", component: { template: "<div />" } },
      { path: "/search", name: "search", component: { template: "<div />" } },
      { path: "/login", name: "login", component: { template: "<div />" } },
      { path: "/pages/:slug", name: "page-detail", component: PageView },
    ],
  });
  return router;
}

describe("PageView rating stars", () => {
  beforeEach(() => {
    setActivePinia(createPinia());
  });

  async function setUpCurrentPage() {
    const router = makeRouter();
    const pagesStore = usePagesStore();
    pagesStore.current = {
      page: { id: 1, slug: "getting-started", title: "Getting Started", meta_title: null, meta_description: null },
      version: { content_html: "<p>hello</p>" },
    };
    pagesStore.tree = [{ id: 1, slug: "getting-started", title: "Getting Started", parent_id: null }];
    vi.spyOn(pagesStore, "fetchBySlug").mockResolvedValue(undefined as any);
    vi.spyOn(pagesStore, "fetchTree").mockResolvedValue(undefined as any);

    await router.push("/pages/getting-started");
    await router.isReady();

    const wrapper = mount(PageView, { global: { plugins: [router] } });
    await wrapper.vm.$nextTick();
    return { wrapper, pagesStore };
  }

  it("submits the clicked star's score and visually highlights the selected rating", async () => {
    const { wrapper, pagesStore } = await setUpCurrentPage();
    const submitSpy = vi.spyOn(pagesStore, "submitRating").mockResolvedValue(undefined as any);

    const stars = wrapper.findAll('[data-testid^="rating-star-"]');
    expect(stars).toHaveLength(5);

    await stars[2].trigger("click");
    await wrapper.vm.$nextTick();

    expect(submitSpy).toHaveBeenCalledWith("getting-started", 3);
    expect(stars[0].classes()).toContain("text-yellow-400");
    expect(stars[1].classes()).toContain("text-yellow-400");
    expect(stars[2].classes()).toContain("text-yellow-400");
    expect(stars[3].classes()).not.toContain("text-yellow-400");
    expect(stars[4].classes()).not.toContain("text-yellow-400");
    expect(wrapper.find('[data-testid="rating-thanks"]').exists()).toBe(true);
  });

  it("loads version history from the public endpoint when Show version history is clicked", async () => {
    const { wrapper, pagesStore } = await setUpCurrentPage();
    const publicHistorySpy = vi.spyOn(pagesStore, "fetchPublicVersionHistory").mockResolvedValue([
      { id: 1, version_number: 1, status: "published", created_at: "2026-07-05T09:00:00Z", published_by: "reviewer@example.com" },
    ]);

    const buttons = wrapper.findAll("button");
    const showHistoryButton = buttons.find((b) => b.text() === "Show version history");
    await showHistoryButton!.trigger("click");
    await wrapper.vm.$nextTick();

    expect(publicHistorySpy).toHaveBeenCalledWith(1);
  });
});
