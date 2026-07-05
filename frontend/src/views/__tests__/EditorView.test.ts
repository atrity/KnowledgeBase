import { describe, it, expect, vi, beforeEach } from "vitest";
import { mount, flushPromises } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { createRouter, createMemoryHistory } from "vue-router";
import EditorView from "../EditorView.vue";
import { usePagesStore } from "../../stores/pages";

function makeRouter() {
  return createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: "/editor", name: "editor", component: EditorView },
      { path: "/editor/new", name: "editor-new-page", component: { template: "<div />" } },
      { path: "/editor/:pageId/edit", name: "editor-edit-page", component: { template: "<div />" } },
    ],
  });
}

describe("EditorView", () => {
  beforeEach(() => setActivePinia(createPinia()));

  async function mountView() {
    const router = makeRouter();
    const pagesStore = usePagesStore();
    vi.spyOn(pagesStore, "fetchMyPages").mockImplementation(async () => {
      pagesStore.myPages = [
        { id: 3, slug: "my-draft", title: "My Draft", parent_id: null, status: "draft" },
      ];
    });
    vi.spyOn(pagesStore, "fetchAllPages").mockResolvedValue(undefined as any);

    await router.push("/editor");
    await router.isReady();
    const wrapper = mount(EditorView, { global: { plugins: [router] } });
    await flushPromises();
    return { wrapper };
  }

  it("fetches my pages and renders the page list with an Add Page link", async () => {
    const { wrapper } = await mountView();

    expect(wrapper.find('[data-testid="editor-pages-add"]').attributes("href")).toBe("/editor/new");
    expect(wrapper.find('[data-testid="editor-page-row-3"]').exists()).toBe(true);
    expect(wrapper.find('[data-testid="editor-page-status-3"]').text()).toBe("draft");
  });

  it("links each row's Edit button to that page's edit route", async () => {
    const { wrapper } = await mountView();

    expect(wrapper.find('[data-testid="editor-page-edit-3"]').attributes("href")).toBe("/editor/3/edit");
  });

  it("shows a placeholder message when the editor has no pages yet", async () => {
    const router = makeRouter();
    const pagesStore = usePagesStore();
    vi.spyOn(pagesStore, "fetchMyPages").mockResolvedValue(undefined as any);
    vi.spyOn(pagesStore, "fetchAllPages").mockResolvedValue(undefined as any);

    await router.push("/editor");
    await router.isReady();
    const wrapper = mount(EditorView, { global: { plugins: [router] } });
    await flushPromises();

    expect(wrapper.text()).toContain("You haven't created any pages yet.");
  });
});
