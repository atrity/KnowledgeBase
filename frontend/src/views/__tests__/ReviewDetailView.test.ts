import { describe, it, expect, vi, beforeEach } from "vitest";
import { mount, flushPromises } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { createRouter, createMemoryHistory } from "vue-router";
import ReviewDetailView from "../ReviewDetailView.vue";
import { useReviewStore } from "../../stores/review";

function makeRouter() {
  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: "/review", name: "review", component: { template: "<div />" } },
      { path: "/review/:versionId", name: "review-detail", component: ReviewDetailView },
    ],
  });
  return router;
}

const sampleVersion = {
  id: 5,
  page_id: 9,
  page_title: "Installation Guide",
  page_slug: "installation-guide",
  content_html: "<p>original content</p>",
  author_email: "editor@example.com",
  submitted_at: "2026-07-05T09:30:00Z",
  status: "pending_review",
};

describe("ReviewDetailView", () => {
  beforeEach(() => setActivePinia(createPinia()));

  async function mountDetail() {
    const router = makeRouter();
    const reviewStore = useReviewStore();
    vi.spyOn(reviewStore, "fetchVersion").mockResolvedValue({ ...sampleVersion });

    await router.push("/review/5");
    await router.isReady();
    const wrapper = mount(ReviewDetailView, { global: { plugins: [router] } });
    await flushPromises();
    return { wrapper, reviewStore, router };
  }

  it("loads the version content into the editor and preview pane", async () => {
    const { wrapper } = await mountDetail();
    expect(wrapper.find('[data-testid="review-detail-preview"]').html()).toContain("original content");
  });

  it("updates the preview pane live as the editor content changes", async () => {
    const { wrapper } = await mountDetail();
    const editor = wrapper.findComponent({ name: "RichTextEditor" });
    await editor.vm.$emit("update:modelValue", "<p>edited content</p>");
    await wrapper.vm.$nextTick();

    expect(wrapper.find('[data-testid="review-detail-preview"]').html()).toContain("edited content");
  });

  it("calls reject with the version id and comment, then navigates back to /review", async () => {
    const { wrapper, reviewStore, router } = await mountDetail();
    const rejectSpy = vi.spyOn(reviewStore, "reject").mockResolvedValue({});
    const pushSpy = vi.spyOn(router, "push");

    await wrapper.find('[data-testid="review-detail-comment"]').setValue("needs work");
    await wrapper.find('[data-testid="review-detail-reject"]').trigger("click");
    await flushPromises();

    expect(rejectSpy).toHaveBeenCalledWith(5, "needs work");
    expect(pushSpy).toHaveBeenCalledWith("/review");
  });

  it("calls editPublish with the version id and current content, then navigates back to /review", async () => {
    const { wrapper, reviewStore, router } = await mountDetail();
    const publishSpy = vi.spyOn(reviewStore, "editPublish").mockResolvedValue({});
    const pushSpy = vi.spyOn(router, "push");

    const editor = wrapper.findComponent({ name: "RichTextEditor" });
    await editor.vm.$emit("update:modelValue", "<p>final content</p>");
    await wrapper.find('[data-testid="review-detail-edit-publish"]').trigger("click");
    await flushPromises();

    expect(publishSpy).toHaveBeenCalledWith(5, "<p>final content</p>");
    expect(pushSpy).toHaveBeenCalledWith("/review");
  });

  it("shows an error and does not render the panes when fetchVersion fails", async () => {
    const router = makeRouter();
    const reviewStore = useReviewStore();
    vi.spyOn(reviewStore, "fetchVersion").mockRejectedValue(new Error("not found"));

    await router.push("/review/5");
    await router.isReady();
    const wrapper = mount(ReviewDetailView, { global: { plugins: [router] } });
    await flushPromises();

    expect(wrapper.find('[data-testid="review-detail-error"]').exists()).toBe(true);
    expect(wrapper.find('[data-testid="review-detail-preview"]').exists()).toBe(false);
  });
});
