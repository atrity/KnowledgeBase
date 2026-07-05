import { describe, it, expect, vi, beforeEach } from "vitest";
import { mount, flushPromises } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import EditorView from "../EditorView.vue";
import { usePagesStore } from "../../stores/pages";

describe("EditorView", () => {
  beforeEach(() => setActivePinia(createPinia()));

  it("fetches my pages and all pages, and renders the page list with an Add Page button", async () => {
    const pagesStore = usePagesStore();
    vi.spyOn(pagesStore, "fetchMyPages").mockImplementation(async () => {
      pagesStore.myPages = [
        { id: 3, slug: "my-page", title: "My Page", parent_id: null, status: "draft" },
        { id: 4, slug: "my-other-page", title: "My Other Page", parent_id: 1, status: "published" },
      ];
    });
    vi.spyOn(pagesStore, "fetchAllPages").mockImplementation(async () => {
      pagesStore.allPages = [
        { id: 1, slug: "intro", title: "Intro", parent_id: null, status: "published" },
        { id: 3, slug: "my-page", title: "My Page", parent_id: null, status: "draft" },
        { id: 4, slug: "my-other-page", title: "My Other Page", parent_id: 1, status: "published" },
      ];
    });

    const wrapper = mount(EditorView);
    await flushPromises();

    expect(pagesStore.fetchMyPages).toHaveBeenCalled();
    expect(pagesStore.fetchAllPages).toHaveBeenCalled();
    expect(wrapper.find('[data-testid="editor-pages-add"]').exists()).toBe(true);
    expect(wrapper.find('[data-testid="editor-page-row-3"]').exists()).toBe(true);
    expect(wrapper.find('[data-testid="editor-page-row-4"]').exists()).toBe(true);
    expect(wrapper.find('[data-testid="editor-page-status-3"]').text()).toBe("draft");
  });

  it("shows a placeholder message when the editor has no pages yet", async () => {
    const pagesStore = usePagesStore();
    vi.spyOn(pagesStore, "fetchMyPages").mockResolvedValue(undefined as any);
    vi.spyOn(pagesStore, "fetchAllPages").mockResolvedValue(undefined as any);

    const wrapper = mount(EditorView);
    await flushPromises();

    expect(wrapper.text()).toContain("You haven't created any pages yet.");
  });

  it("opens the Add Page modal with the full page tree when the Add Page button is clicked", async () => {
    const pagesStore = usePagesStore();
    vi.spyOn(pagesStore, "fetchMyPages").mockImplementation(async () => {
      pagesStore.myPages = [{ id: 3, slug: "my-page", title: "My Page", parent_id: null, status: "draft" }];
    });
    vi.spyOn(pagesStore, "fetchAllPages").mockImplementation(async () => {
      pagesStore.allPages = [
        { id: 1, slug: "intro", title: "Intro", parent_id: null, status: "published" },
        { id: 3, slug: "my-page", title: "My Page", parent_id: null, status: "draft" },
      ];
    });

    const wrapper = mount(EditorView);
    await flushPromises();
    await wrapper.find('[data-testid="editor-pages-add"]').trigger("click");

    const addModal = wrapper.findComponent({ name: "AddPageModal" });
    expect(addModal.exists()).toBe(true);
    expect(addModal.props("pages")).toEqual(pagesStore.allPages);
  });

  it("opens the Edit Page modal for a specific row when its Edit button is clicked", async () => {
    const pagesStore = usePagesStore();
    vi.spyOn(pagesStore, "fetchMyPages").mockImplementation(async () => {
      pagesStore.myPages = [{ id: 3, slug: "my-page", title: "My Page", parent_id: null, status: "draft" }];
    });
    vi.spyOn(pagesStore, "fetchAllPages").mockResolvedValue(undefined as any);

    const wrapper = mount(EditorView);
    await flushPromises();
    await wrapper.find('[data-testid="editor-page-edit-3"]').trigger("click");

    expect(wrapper.findComponent({ name: "EditPageModal" }).exists()).toBe(true);
  });
});
