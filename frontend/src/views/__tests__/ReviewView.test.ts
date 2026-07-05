import { describe, it, expect, vi, beforeEach } from "vitest";
import { mount } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import { createRouter, createMemoryHistory } from "vue-router";
import ReviewView from "../ReviewView.vue";
import { useReviewStore } from "../../stores/review";

function makeRouter() {
  return createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: "/review", name: "review", component: ReviewView },
      { path: "/review/:versionId", name: "review-detail", component: { template: "<div />" } },
    ],
  });
}

describe("ReviewView", () => {
  beforeEach(() => setActivePinia(createPinia()));

  it("renders one row per pending version with title, submitter, submitted date, and an Action link", async () => {
    const router = makeRouter();
    const reviewStore = useReviewStore();
    vi.spyOn(reviewStore, "fetchQueue").mockImplementation(async () => {
      reviewStore.queue = [
        {
          id: 5,
          page_id: 9,
          page_title: "Installation Guide",
          page_slug: "installation-guide",
          content_html: "<p>x</p>",
          author_email: "editor@example.com",
          submitted_at: "2026-07-05T09:30:00Z",
          status: "pending_review",
        },
      ];
    });

    await router.push("/review");
    await router.isReady();
    const wrapper = mount(ReviewView, { global: { plugins: [router] } });
    await wrapper.vm.$nextTick();

    const row = wrapper.find('[data-testid="review-row-5"]');
    expect(row.text()).toContain("Installation Guide");
    expect(row.text()).toContain("editor@example.com");
    expect(row.text()).toContain("05/07/2026");

    const action = wrapper.find('[data-testid="review-action-5"]');
    expect(action.attributes("href")).toBe("/review/5");
  });

  it("does not crash and shows a placeholder when submitted_at is null", async () => {
    const router = makeRouter();
    const reviewStore = useReviewStore();
    vi.spyOn(reviewStore, "fetchQueue").mockImplementation(async () => {
      reviewStore.queue = [
        {
          id: 6,
          page_id: 10,
          page_title: "Legacy Submission",
          page_slug: "legacy-submission",
          content_html: "<p>x</p>",
          author_email: "legacy@example.com",
          submitted_at: null,
          status: "pending_review",
        },
      ];
    });

    await router.push("/review");
    await router.isReady();
    const wrapper = mount(ReviewView, { global: { plugins: [router] } });
    await wrapper.vm.$nextTick();

    const row = wrapper.find('[data-testid="review-row-6"]');
    expect(row.text()).toContain("Legacy Submission");
    expect(row.text()).toContain("—");
  });

  it("shows the empty state when there are no pending submissions", async () => {
    const router = makeRouter();
    const reviewStore = useReviewStore();
    vi.spyOn(reviewStore, "fetchQueue").mockResolvedValue(undefined as any);

    await router.push("/review");
    await router.isReady();
    const wrapper = mount(ReviewView, { global: { plugins: [router] } });
    await wrapper.vm.$nextTick();

    expect(wrapper.text()).toContain("No pending submissions.");
  });
});
