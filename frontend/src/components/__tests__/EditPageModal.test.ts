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
});
