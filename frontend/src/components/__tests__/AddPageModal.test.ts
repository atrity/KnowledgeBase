import { describe, it, expect, vi, beforeEach } from "vitest";
import { mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import AddPageModal from "../AddPageModal.vue";
import { useEditorStore } from "../../stores/editor";

const pages = [{ id: 1, slug: "getting-started", title: "Getting Started", parent_id: null }];

describe("AddPageModal", () => {
  beforeEach(() => setActivePinia(createPinia()));

  it("auto-slugifies the title until the slug is manually edited", async () => {
    const wrapper = mount(AddPageModal, { props: { pages } });
    await wrapper.find('[data-testid="add-page-title"]').setValue("My New Page!");
    expect((wrapper.find('[data-testid="add-page-slug"]').element as HTMLInputElement).value).toBe("my-new-page");

    await wrapper.find('[data-testid="add-page-slug"]').setValue("custom-slug");
    await wrapper.find('[data-testid="add-page-title"]').setValue("Something Else Entirely");
    expect((wrapper.find('[data-testid="add-page-slug"]').element as HTMLInputElement).value).toBe("custom-slug");
  });

  it("calls createPage with the selected parent_id and emits created+close on Save Draft", async () => {
    const wrapper = mount(AddPageModal, { props: { pages } });
    const editorStore = useEditorStore();
    const createSpy = vi.spyOn(editorStore, "createPage").mockResolvedValue({ page: { id: 42 } });

    await wrapper.find('[data-testid="add-page-title"]').setValue("Child Page");
    await wrapper.find('[data-testid="parent-combobox-input"]').trigger("focus");
    await wrapper.find('[data-testid="parent-combobox-option-1"]').trigger("click");
    await wrapper.find('[data-testid="add-page-save-draft"]').trigger("click");
    await wrapper.vm.$nextTick();

    expect(createSpy).toHaveBeenCalledWith(expect.objectContaining({ title: "Child Page", parent_id: 1 }));
    expect(wrapper.emitted("created")).toBeTruthy();
    expect(wrapper.emitted("close")).toBeTruthy();
  });

  it("calls submitForReview after createPage when Submit for Review is clicked", async () => {
    const wrapper = mount(AddPageModal, { props: { pages } });
    const editorStore = useEditorStore();
    vi.spyOn(editorStore, "createPage").mockResolvedValue({ page: { id: 42 } });
    const submitSpy = vi.spyOn(editorStore, "submitForReview").mockResolvedValue({});

    await wrapper.find('[data-testid="add-page-title"]').setValue("Reviewed Page");
    await wrapper.find('[data-testid="add-page-submit-review"]').trigger("click");
    await wrapper.vm.$nextTick();

    expect(submitSpy).toHaveBeenCalledWith(42);
    expect(wrapper.emitted("created")).toBeTruthy();
  });

  it("emits close when Cancel is clicked", async () => {
    const wrapper = mount(AddPageModal, { props: { pages } });
    await wrapper.find('[data-testid="add-page-cancel"]').trigger("click");
    expect(wrapper.emitted("close")).toBeTruthy();
  });

  it("renders a live preview pane that mirrors the editor content", async () => {
    const wrapper = mount(AddPageModal, { props: { pages } });
    expect(wrapper.find('[data-testid="add-page-preview"]').html()).toContain("Start writing...");

    const editor = wrapper.findComponent({ name: "RichTextEditor" });
    await editor.vm.$emit("update:modelValue", "<p>live preview check</p>");
    await wrapper.vm.$nextTick();

    expect(wrapper.find('[data-testid="add-page-preview"]').html()).toContain("live preview check");
  });
});
