import { describe, it, expect, vi, beforeEach } from "vitest";
import { mount, flushPromises } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import EditPageModal from "../EditPageModal.vue";
import { useEditorStore } from "../../stores/editor";

describe("EditPageModal", () => {
  beforeEach(() => setActivePinia(createPinia()));

  it("loads the active draft's content when one exists", async () => {
    const editorStore = useEditorStore();
    vi.spyOn(editorStore, "fetchVersions").mockResolvedValue([
      { id: 1, status: "superseded", content_html: "<p>old</p>" },
      { id: 2, status: "draft", content_html: "<p>current draft</p>" },
    ]);
    const createDraftSpy = vi.spyOn(editorStore, "createDraftFromPublished");

    const wrapper = mount(EditPageModal, { props: { page: { id: 7, title: "Test Page", status: "draft" } } });
    await flushPromises();

    expect(createDraftSpy).not.toHaveBeenCalled();
    expect(wrapper.html()).toContain("current draft");
  });

  it("creates a new draft from published content when no active draft exists", async () => {
    const editorStore = useEditorStore();
    vi.spyOn(editorStore, "fetchVersions").mockResolvedValue([
      { id: 1, status: "published", content_html: "<p>live content</p>" },
    ]);
    vi.spyOn(editorStore, "createDraftFromPublished").mockResolvedValue({
      id: 2,
      status: "draft",
      content_html: "<p>live content</p>",
    });

    const wrapper = mount(EditPageModal, { props: { page: { id: 7, title: "Test Page", status: "published" } } });
    await flushPromises();

    expect(editorStore.createDraftFromPublished).toHaveBeenCalledWith(7);
    expect(wrapper.html()).toContain("live content");
  });

  it("saves via updateDraft and emits updated+close", async () => {
    const editorStore = useEditorStore();
    vi.spyOn(editorStore, "fetchVersions").mockResolvedValue([
      { id: 2, status: "draft", content_html: "<p>current draft</p>" },
    ]);
    const updateSpy = vi.spyOn(editorStore, "updateDraft").mockResolvedValue({});

    const wrapper = mount(EditPageModal, { props: { page: { id: 7, title: "Test Page", status: "draft" } } });
    await flushPromises();
    await wrapper.find('[data-testid="edit-page-save-draft"]').trigger("click");
    await flushPromises();

    expect(updateSpy).toHaveBeenCalledWith(7, expect.any(String));
    expect(wrapper.emitted("updated")).toBeTruthy();
    expect(wrapper.emitted("close")).toBeTruthy();
  });

  it("disables Save Draft and Submit for Review, and shows a notice, when the active draft is pending_review", async () => {
    const editorStore = useEditorStore();
    vi.spyOn(editorStore, "fetchVersions").mockResolvedValue([
      { id: 2, status: "pending_review", content_html: "<p>awaiting review</p>" },
    ]);
    const updateSpy = vi.spyOn(editorStore, "updateDraft");
    const submitSpy = vi.spyOn(editorStore, "submitForReview");

    const wrapper = mount(EditPageModal, { props: { page: { id: 7, title: "Test Page", status: "pending_review" } } });
    await flushPromises();

    expect(wrapper.find('[data-testid="edit-page-pending-review-notice"]').exists()).toBe(true);
    const saveButton = wrapper.find('[data-testid="edit-page-save-draft"]');
    const submitButton = wrapper.find('[data-testid="edit-page-submit-review"]');
    expect((saveButton.element as HTMLButtonElement).disabled).toBe(true);
    expect((submitButton.element as HTMLButtonElement).disabled).toBe(true);

    await saveButton.trigger("click");
    await submitButton.trigger("click");
    expect(updateSpy).not.toHaveBeenCalled();
    expect(submitSpy).not.toHaveBeenCalled();
  });

  it("emits close when Cancel is clicked", async () => {
    const editorStore = useEditorStore();
    vi.spyOn(editorStore, "fetchVersions").mockResolvedValue([
      { id: 2, status: "draft", content_html: "<p>current draft</p>" },
    ]);

    const wrapper = mount(EditPageModal, { props: { page: { id: 7, title: "Test Page", status: "draft" } } });
    await flushPromises();
    await wrapper.find('[data-testid="edit-page-cancel"]').trigger("click");
    expect(wrapper.emitted("close")).toBeTruthy();
  });

  it("renders a live preview pane that mirrors the editor content", async () => {
    const editorStore = useEditorStore();
    vi.spyOn(editorStore, "fetchVersions").mockResolvedValue([
      { id: 2, status: "draft", content_html: "<p>current draft</p>" },
    ]);

    const wrapper = mount(EditPageModal, { props: { page: { id: 7, title: "Test Page", status: "draft" } } });
    await flushPromises();

    expect(wrapper.find('[data-testid="edit-page-preview"]').html()).toContain("current draft");

    const editor = wrapper.findComponent({ name: "RichTextEditor" });
    await editor.vm.$emit("update:modelValue", "<p>edited preview check</p>");
    await wrapper.vm.$nextTick();

    expect(wrapper.find('[data-testid="edit-page-preview"]').html()).toContain("edited preview check");
  });
});
