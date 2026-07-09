import { describe, it, expect, vi, beforeEach } from "vitest";
import { mount, flushPromises } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { createRouter, createMemoryHistory } from "vue-router";
import EditPageView from "../EditPageView.vue";
import { useEditorStore } from "../../stores/editor";
import { usePagesStore } from "../../stores/pages";

function makeRouter() {
  return createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: "/editor", name: "editor", component: { template: "<div />" } },
      {
        path: "/editor/:pageId/edit",
        name: "editor-edit-page",
        component: EditPageView,
        meta: { backTo: "/editor" },
      },
    ],
  });
}

const existingPage = {
  id: 7,
  slug: "existing-page",
  title: "Existing Page",
  parent_id: null,
  meta_title: "Existing Meta Title",
  meta_description: "Existing meta description",
  status: "draft",
};

describe("EditPageView", () => {
  beforeEach(() => setActivePinia(createPinia()));

  async function mountView(versions: any[], setup?: (editorStore: ReturnType<typeof useEditorStore>) => void) {
    const router = makeRouter();
    const pagesStore = usePagesStore();
    vi.spyOn(pagesStore, "fetchAllPages").mockImplementation(async () => {
      pagesStore.allPages = [existingPage];
    });
    const editorStore = useEditorStore();
    vi.spyOn(editorStore, "fetchVersions").mockResolvedValue(versions);
    setup?.(editorStore);

    await router.push("/editor/7/edit");
    await router.isReady();
    const wrapper = mount(EditPageView, { global: { plugins: [router] } });
    await flushPromises();
    return { wrapper, router, editorStore, pagesStore };
  }

  it("loads all existing fields and content into the form", async () => {
    const { wrapper } = await mountView([{ id: 1, status: "draft", content_html: "<p>current draft</p>" }]);

    expect((wrapper.find('[data-testid="edit-page-title"]').element as HTMLInputElement).value).toBe("Existing Page");
    expect((wrapper.find('[data-testid="edit-page-slug"]').element as HTMLInputElement).value).toBe("existing-page");
    await wrapper.find('[data-testid="edit-page-preview-toggle"]').trigger("click");
    expect(wrapper.find('[data-testid="edit-page-preview"]').html()).toContain("current draft");
  });

  it("hides the preview until the toggle is clicked", async () => {
    const { wrapper } = await mountView([{ id: 1, status: "draft", content_html: "<p>current draft</p>" }]);
    expect(wrapper.find('[data-testid="edit-page-preview"]').exists()).toBe(false);
    await wrapper.find('[data-testid="edit-page-preview-toggle"]').trigger("click");
    expect(wrapper.find('[data-testid="edit-page-preview"]').exists()).toBe(true);
  });

  it("loads the meta title/description and saves them together with the other fields", async () => {
    const { wrapper, editorStore } = await mountView([{ id: 1, status: "draft", content_html: "<p>x</p>" }]);
    const detailsSpy = vi.spyOn(editorStore, "updatePageDetails").mockResolvedValue({});
    vi.spyOn(editorStore, "updateDraft").mockResolvedValue({});

    expect((wrapper.find('[data-testid="edit-page-meta-title"]').element as HTMLInputElement).value).toBe(
      "Existing Meta Title",
    );
    expect((wrapper.find('[data-testid="edit-page-meta-description"]').element as HTMLTextAreaElement).value).toBe(
      "Existing meta description",
    );

    await wrapper.find('[data-testid="edit-page-meta-title"]').setValue("New SEO Title");
    await wrapper.find('[data-testid="edit-page-save-draft"]').trigger("click");
    await flushPromises();

    expect(detailsSpy).toHaveBeenCalledWith(
      7,
      expect.objectContaining({ meta_title: "New SEO Title", meta_description: "Existing meta description" }),
    );
  });

  it("does not auto-overwrite the loaded slug when the title is unchanged", async () => {
    const { wrapper } = await mountView([{ id: 1, status: "draft", content_html: "<p>x</p>" }]);
    await wrapper.vm.$nextTick();
    expect((wrapper.find('[data-testid="edit-page-slug"]').element as HTMLInputElement).value).toBe("existing-page");
  });

  it("auto-syncs the slug when the title is edited after load", async () => {
    const { wrapper } = await mountView([{ id: 1, status: "draft", content_html: "<p>x</p>" }]);
    await wrapper.find('[data-testid="edit-page-title"]').setValue("Brand New Title");
    expect((wrapper.find('[data-testid="edit-page-slug"]').element as HTMLInputElement).value).toBe("brand-new-title");
  });

  it("creates a new draft from published content when no active draft exists", async () => {
    const { wrapper, editorStore } = await mountView(
      [{ id: 1, status: "published", content_html: "<p>live content</p>" }],
      (store) => {
        vi.spyOn(store, "createDraftFromPublished").mockResolvedValue({ content_html: "<p>new draft content</p>" });
      },
    );
    expect(vi.mocked(editorStore.createDraftFromPublished)).toHaveBeenCalledWith(7);
    await wrapper.find('[data-testid="edit-page-preview-toggle"]').trigger("click");
    expect(wrapper.find('[data-testid="edit-page-preview"]').html()).not.toContain("live content");
  });

  it("saves metadata and content together, then navigates to backTo, on Save Draft", async () => {
    const { wrapper, router, editorStore } = await mountView([{ id: 1, status: "draft", content_html: "<p>current draft</p>" }]);
    const detailsSpy = vi.spyOn(editorStore, "updatePageDetails").mockResolvedValue({});
    const draftSpy = vi.spyOn(editorStore, "updateDraft").mockResolvedValue({});
    const pushSpy = vi.spyOn(router, "push");

    await wrapper.find('[data-testid="edit-page-title"]').setValue("Updated Title");
    await wrapper.find('[data-testid="edit-page-save-draft"]').trigger("click");
    await flushPromises();

    expect(detailsSpy).toHaveBeenCalledWith(
      7,
      expect.objectContaining({ title: "Updated Title", slug: "updated-title" }),
    );
    expect(draftSpy).toHaveBeenCalledWith(7, expect.any(String));
    expect(pushSpy).toHaveBeenCalledWith("/editor");
  });

  it("disables Save Draft and Submit for Review when the active draft is pending_review", async () => {
    const { wrapper } = await mountView([{ id: 1, status: "pending_review", content_html: "<p>awaiting review</p>" }]);

    expect(wrapper.find('[data-testid="edit-page-pending-review-notice"]').exists()).toBe(true);
    expect((wrapper.find('[data-testid="edit-page-save-draft"]').element as HTMLButtonElement).disabled).toBe(true);
    expect((wrapper.find('[data-testid="edit-page-submit-review"]').element as HTMLButtonElement).disabled).toBe(true);
  });
});
