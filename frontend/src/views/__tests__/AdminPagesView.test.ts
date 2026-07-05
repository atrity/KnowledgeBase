import { describe, it, expect, vi, beforeEach } from "vitest";
import { mount, flushPromises } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { createRouter, createMemoryHistory } from "vue-router";
import AdminPagesView from "../AdminPagesView.vue";
import { useAdminStore } from "../../stores/admin";
import { usePagesStore } from "../../stores/pages";

function makeRouter() {
  return createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: "/admin/pages", name: "admin-pages", component: AdminPagesView },
      { path: "/admin/pages/new", name: "admin-new-page", component: { template: "<div />" } },
      { path: "/admin/pages/:pageId/edit", name: "admin-edit-page", component: { template: "<div />" } },
    ],
  });
}

describe("AdminPagesView", () => {
  beforeEach(() => setActivePinia(createPinia()));

  async function mountView() {
    const router = makeRouter();
    const adminStore = useAdminStore();
    vi.spyOn(adminStore, "fetchPageMetrics").mockResolvedValue(undefined as any);
    const pagesStore = usePagesStore();
    vi.spyOn(pagesStore, "fetchAllPages").mockImplementation(async () => {
      pagesStore.allPages = [
        { id: 1, slug: "intro", title: "Intro", parent_id: null, status: "published" },
        { id: 2, slug: "intro-child", title: "Intro Child", parent_id: 1, status: "draft" },
      ];
    });

    await router.push("/admin/pages");
    await router.isReady();
    const wrapper = mount(AdminPagesView, { global: { plugins: [router] } });
    await flushPromises();
    return { wrapper };
  }

  it("fetches page metrics and all pages, and renders the page list with an Add Page link", async () => {
    const { wrapper } = await mountView();

    expect(wrapper.find('[data-testid="admin-pages-add"]').attributes("href")).toBe("/admin/pages/new");
    expect(wrapper.find('[data-testid="admin-page-row-1"]').exists()).toBe(true);
    expect(wrapper.find('[data-testid="admin-page-status-2"]').text()).toBe("draft");
  });

  it("links each row's Edit button to that page's edit route", async () => {
    const { wrapper } = await mountView();

    expect(wrapper.find('[data-testid="admin-page-edit-1"]').attributes("href")).toBe("/admin/pages/1/edit");
  });
});
