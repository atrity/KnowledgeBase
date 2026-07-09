import { describe, it, expect, vi, beforeEach } from "vitest";
import { mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { createRouter, createMemoryHistory } from "vue-router";
import AddPageView from "../AddPageView.vue";
import { useEditorStore } from "../../stores/editor";
import { usePagesStore } from "../../stores/pages";

function makeRouter() {
  return createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: "/editor", name: "editor", component: { template: "<div />" } },
      {
        path: "/editor/new",
        name: "editor-new-page",
        component: AddPageView,
        meta: { backTo: "/editor" },
      },
    ],
  });
}

describe("AddPageView", () => {
  beforeEach(() => setActivePinia(createPinia()));

  async function mountView() {
    const router = makeRouter();
    const pagesStore = usePagesStore();
    vi.spyOn(pagesStore, "fetchAllPages").mockImplementation(async () => {
      pagesStore.allPages = [{ id: 1, slug: "getting-started", title: "Getting Started", parent_id: null }];
    });

    await router.push("/editor/new");
    await router.isReady();
    const wrapper = mount(AddPageView, { global: { plugins: [router] } });
    await wrapper.vm.$nextTick();
    return { wrapper, router };
  }

  it("auto-slugifies the title until the slug is manually edited", async () => {
    const { wrapper } = await mountView();
    await wrapper.find('[data-testid="add-page-title"]').setValue("My New Page!");
    expect((wrapper.find('[data-testid="add-page-slug"]').element as HTMLInputElement).value).toBe("my-new-page");

    await wrapper.find('[data-testid="add-page-slug"]').setValue("custom-slug");
    await wrapper.find('[data-testid="add-page-title"]').setValue("Something Else Entirely");
    expect((wrapper.find('[data-testid="add-page-slug"]').element as HTMLInputElement).value).toBe("custom-slug");
  });

  it("creates the page with the selected parent and navigates to backTo on Save Draft", async () => {
    const { wrapper, router } = await mountView();
    const editorStore = useEditorStore();
    const createSpy = vi.spyOn(editorStore, "createPage").mockResolvedValue({ page: { id: 42 } });
    const pushSpy = vi.spyOn(router, "push");

    await wrapper.find('[data-testid="add-page-title"]').setValue("Child Page");
    await wrapper.find('[data-testid="parent-combobox-input"]').trigger("focus");
    await wrapper.find('[data-testid="parent-combobox-option-1"]').trigger("click");
    await wrapper.find('[data-testid="add-page-save-draft"]').trigger("click");
    await wrapper.vm.$nextTick();

    expect(createSpy).toHaveBeenCalledWith(expect.objectContaining({ title: "Child Page", parent_id: 1 }));
    expect(pushSpy).toHaveBeenCalledWith("/editor");
  });

  it("submits for review after creating, then navigates to backTo", async () => {
    const { wrapper, router } = await mountView();
    const editorStore = useEditorStore();
    vi.spyOn(editorStore, "createPage").mockResolvedValue({ page: { id: 42 } });
    const submitSpy = vi.spyOn(editorStore, "submitForReview").mockResolvedValue({});
    const pushSpy = vi.spyOn(router, "push");

    await wrapper.find('[data-testid="add-page-title"]').setValue("Reviewed Page");
    await wrapper.find('[data-testid="add-page-submit-review"]').trigger("click");
    await wrapper.vm.$nextTick();

    expect(submitSpy).toHaveBeenCalledWith(42);
    expect(pushSpy).toHaveBeenCalledWith("/editor");
  });

  it("hides the preview until the toggle is clicked", async () => {
    const { wrapper } = await mountView();
    expect(wrapper.find('[data-testid="add-page-preview"]').exists()).toBe(false);
    await wrapper.find('[data-testid="add-page-preview-toggle"]').trigger("click");
    expect(wrapper.find('[data-testid="add-page-preview"]').exists()).toBe(true);
  });

  it("shows a preview pane that mirrors the editor content when toggled", async () => {
    const { wrapper } = await mountView();

    const editor = wrapper.findComponent({ name: "RichTextEditor" });
    await editor.vm.$emit("update:modelValue", "<p>live preview check</p>");
    await wrapper.find('[data-testid="add-page-preview-toggle"]').trigger("click");

    expect(wrapper.find('[data-testid="add-page-preview"]').html()).toContain("live preview check");
  });
});
