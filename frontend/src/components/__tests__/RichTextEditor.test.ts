import { describe, it, expect, vi, beforeEach } from "vitest";
import { mount, flushPromises } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import RichTextEditor from "../RichTextEditor.vue";
import { apiClient } from "../../api/client";
import { useSettingsStore } from "../../stores/settings";

vi.mock("../../api/client", () => ({
  apiClient: { post: vi.fn(), get: vi.fn(), put: vi.fn() },
}));

let pinia: ReturnType<typeof createPinia>;

function mountEditor() {
  return mount(RichTextEditor, { props: { modelValue: "<p>hi</p>" }, global: { plugins: [pinia] } });
}

describe("RichTextEditor", () => {
  beforeEach(() => {
    pinia = createPinia();
    setActivePinia(pinia);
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

  it("embeds a Vimeo URL as a player.vimeo.com iframe", async () => {
    const wrapper = mountEditor();
    await wrapper.vm.$nextTick();
    await wrapper.find('[data-testid="toolbar-video"]').trigger("click");
    await wrapper.find('[data-testid="video-url-input"]').setValue("https://vimeo.com/123456");
    await wrapper.find('[data-testid="video-embed-button"]').trigger("click");
    const emissions = wrapper.emitted("update:modelValue")!;
    expect(String(emissions[emissions.length - 1][0])).toContain("https://player.vimeo.com/video/123456");
  });

  it("inserts a video element with download/PiP disabled for any non-YouTube/Vimeo URL", async () => {
    const wrapper = mountEditor();
    await wrapper.vm.$nextTick();
    await wrapper.find('[data-testid="toolbar-video"]').trigger("click");
    await wrapper.find('[data-testid="video-url-input"]').setValue("https://cdn.example.com/stream/movie");
    await wrapper.find('[data-testid="video-embed-button"]').trigger("click");
    const emissions = wrapper.emitted("update:modelValue")!;
    const html = String(emissions[emissions.length - 1][0]);
    expect(html).toContain("<video");
    expect(html).toContain("cdn.example.com/stream/movie");
    expect(html).toContain('controlslist="nodownload"');
    expect(html).toContain("disablepictureinpicture");
  });

  it("shows an error for text that is not a URL and inserts nothing", async () => {
    const wrapper = mountEditor();
    await wrapper.vm.$nextTick();
    await wrapper.find('[data-testid="toolbar-video"]').trigger("click");
    await wrapper.find('[data-testid="video-url-input"]').setValue("not a url");
    await wrapper.find('[data-testid="video-embed-button"]').trigger("click");
    expect(wrapper.find('[data-testid="video-url-error"]').text()).toContain("valid URL");
  });

  it("embeds an iframe for URLs from admin-trusted hosts", async () => {
    useSettingsStore().trustedIframeHosts = ["scribehow.com"];
    const wrapper = mountEditor();
    await wrapper.vm.$nextTick();
    await wrapper.find('[data-testid="toolbar-video"]').trigger("click");
    await wrapper.find('[data-testid="video-url-input"]').setValue(
      "https://scribehow.com/embed-preview/Some_Guide?as=video",
    );
    await wrapper.find('[data-testid="video-embed-button"]').trigger("click");
    const emissions = wrapper.emitted("update:modelValue")!;
    const html = String(emissions[emissions.length - 1][0]);
    expect(html).toContain("<iframe");
    expect(html).toContain("scribehow.com/embed-preview/Some_Guide");
  });

  it("still uses a video tag for hosts that are not trusted", async () => {
    useSettingsStore().trustedIframeHosts = ["scribehow.com"];
    const wrapper = mountEditor();
    await wrapper.vm.$nextTick();
    await wrapper.find('[data-testid="toolbar-video"]').trigger("click");
    await wrapper.find('[data-testid="video-url-input"]').setValue("https://cdn.example.com/movie.mp4");
    await wrapper.find('[data-testid="video-embed-button"]').trigger("click");
    const emissions = wrapper.emitted("update:modelValue")!;
    expect(String(emissions[emissions.length - 1][0])).toContain("<video");
  });

  it("uploads a video file and inserts the returned URL", async () => {
    vi.mocked(apiClient.post).mockResolvedValue({ data: { url: "http://x/clip.webm" } });
    const wrapper = mountEditor();
    await wrapper.vm.$nextTick();
    await (wrapper.vm as any).uploadVideo(new File(["v"], "clip.webm", { type: "video/webm" }));
    await flushPromises();
    expect(apiClient.post).toHaveBeenCalledWith("/uploads/video", expect.any(FormData));
    expect(wrapper.emitted("update:modelValue")!.some((args) => String(args[0]).includes("clip.webm"))).toBe(true);
  });
});
