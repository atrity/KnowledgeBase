import { describe, it, expect, vi, beforeEach } from "vitest";
import { mount, flushPromises } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import AdminPagesView from "../AdminPagesView.vue";
import { useAdminStore } from "../../stores/admin";
import { usePagesStore } from "../../stores/pages";

describe("AdminPagesView", () => {
  beforeEach(() => setActivePinia(createPinia()));

  it("fetches page metrics and all pages, and renders the page list with an Add Page button", async () => {
    const adminStore = useAdminStore();
    vi.spyOn(adminStore, "fetchPageMetrics").mockResolvedValue(undefined as any);
    const pagesStore = usePagesStore();
    vi.spyOn(pagesStore, "fetchAllPages").mockImplementation(async () => {
      pagesStore.allPages = [
        { id: 1, slug: "intro", title: "Intro", parent_id: null, status: "published" },
        { id: 2, slug: "intro-child", title: "Intro Child", parent_id: 1, status: "draft" },
      ];
    });

    const wrapper = mount(AdminPagesView);
    await flushPromises();

    expect(wrapper.find('[data-testid="admin-pages-add"]').exists()).toBe(true);
    expect(wrapper.find('[data-testid="admin-page-row-1"]').exists()).toBe(true);
    expect(wrapper.find('[data-testid="admin-page-status-2"]').text()).toBe("draft");
  });

  it("opens the Add Page modal when the Add Page button is clicked", async () => {
    const adminStore = useAdminStore();
    vi.spyOn(adminStore, "fetchPageMetrics").mockResolvedValue(undefined as any);
    const pagesStore = usePagesStore();
    vi.spyOn(pagesStore, "fetchAllPages").mockResolvedValue(undefined as any);

    const wrapper = mount(AdminPagesView);
    await flushPromises();
    await wrapper.find('[data-testid="admin-pages-add"]').trigger("click");

    expect(wrapper.findComponent({ name: "AddPageModal" }).exists()).toBe(true);
  });

  it("opens the Edit Page modal for a specific row when its Edit button is clicked", async () => {
    const adminStore = useAdminStore();
    vi.spyOn(adminStore, "fetchPageMetrics").mockResolvedValue(undefined as any);
    const pagesStore = usePagesStore();
    vi.spyOn(pagesStore, "fetchAllPages").mockImplementation(async () => {
      pagesStore.allPages = [{ id: 1, slug: "intro", title: "Intro", parent_id: null, status: "published" }];
    });

    const wrapper = mount(AdminPagesView);
    await flushPromises();
    await wrapper.find('[data-testid="admin-page-edit-1"]').trigger("click");

    expect(wrapper.findComponent({ name: "EditPageModal" }).exists()).toBe(true);
  });
});
