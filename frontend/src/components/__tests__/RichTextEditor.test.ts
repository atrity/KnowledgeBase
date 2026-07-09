import { describe, it, expect, vi, beforeEach } from "vitest";
import { mount, flushPromises } from "@vue/test-utils";
import RichTextEditor from "../RichTextEditor.vue";
import { apiClient } from "../../api/client";

vi.mock("../../api/client", () => ({
  apiClient: { post: vi.fn() },
}));

function mountEditor() {
  return mount(RichTextEditor, { props: { modelValue: "<p>hi</p>" } });
}

describe("RichTextEditor", () => {
  beforeEach(() => {
    vi.mocked(apiClient.post).mockReset();
  });

  it("renders the full toolbar", async () => {
    const wrapper = mountEditor();
    await wrapper.vm.$nextTick();
    for (const id of [
      "toolbar-bold",
      "toolbar-h1",
      "toolbar-h2",
      "toolbar-h3",
      "toolbar-bullet-list",
      "toolbar-ordered-list",
      "toolbar-undo",
      "toolbar-redo",
      "toolbar-image",
      "toolbar-video",
      "toolbar-table",
    ]) {
      expect(wrapper.find(`[data-testid="${id}"]`).exists()).toBe(true);
    }
  });

  it("shows an error message when image upload fails", async () => {
    vi.mocked(apiClient.post).mockRejectedValue(new Error("boom"));
    const wrapper = mountEditor();
    await wrapper.vm.$nextTick();
    // Call the upload handler directly with a fake file (file inputs can't be
    // driven programmatically in jsdom).
    await (wrapper.vm as any).uploadImage(new File(["x"], "x.png", { type: "image/png" }));
    await flushPromises();
    expect(wrapper.find('[data-testid="editor-upload-error"]').text()).toContain(
      "Image upload failed",
    );
  });

  it("inserts the uploaded image URL on success", async () => {
    vi.mocked(apiClient.post).mockResolvedValue({ data: { url: "http://x/img.png" } });
    const wrapper = mountEditor();
    await wrapper.vm.$nextTick();
    await (wrapper.vm as any).uploadImage(new File(["x"], "x.png", { type: "image/png" }));
    await flushPromises();
    expect(apiClient.post).toHaveBeenCalledWith("/uploads/image", expect.any(FormData));
    expect(wrapper.emitted("update:modelValue")!.some((args) =>
      String(args[0]).includes('src="http://x/img.png"'),
    )).toBe(true);
  });

  it("shows the markdown equivalent when switching to markdown mode", async () => {
    const wrapper = mount(RichTextEditor, { props: { modelValue: "<h1>Title</h1><p><strong>bold</strong></p>" } });
    await wrapper.vm.$nextTick();
    await wrapper.find('[data-testid="editor-mode-markdown"]').trigger("click");
    const textarea = wrapper.find('[data-testid="editor-markdown-textarea"]');
    expect(textarea.exists()).toBe(true);
    expect((textarea.element as HTMLTextAreaElement).value).toContain("# Title");
    expect((textarea.element as HTMLTextAreaElement).value).toContain("**bold**");
  });

  it("emits converted HTML when markdown is edited", async () => {
    vi.useFakeTimers();
    const wrapper = mount(RichTextEditor, { props: { modelValue: "<p>hi</p>" } });
    await wrapper.vm.$nextTick();
    await wrapper.find('[data-testid="editor-mode-markdown"]').trigger("click");
    await wrapper.find('[data-testid="editor-markdown-textarea"]').setValue("# Hello");
    vi.advanceTimersByTime(400);
    await wrapper.vm.$nextTick();
    const emissions = wrapper.emitted("update:modelValue")!;
    expect(String(emissions[emissions.length - 1][0])).toContain("<h1>Hello</h1>");
    vi.useRealTimers();
  });
});
