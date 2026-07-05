import { describe, it, expect, vi, beforeEach } from "vitest";
import { createPinia, setActivePinia } from "pinia";
import { useReviewStore } from "../review";
import { apiClient } from "../../api/client";

vi.mock("../../api/client", async () => {
  const actual = await vi.importActual<typeof import("../../api/client")>("../../api/client");
  return { ...actual, apiClient: { get: vi.fn(), post: vi.fn() } };
});

describe("review store", () => {
  beforeEach(() => setActivePinia(createPinia()));

  it("fetchQueue populates pending versions", async () => {
    (apiClient.get as any).mockResolvedValueOnce({ data: { queue: [{ id: 1, content_html: "<p>x</p>" }] } });
    const store = useReviewStore();
    await store.fetchQueue();
    expect(store.queue).toHaveLength(1);
  });

  it("reject calls the reject endpoint with a comment", async () => {
    (apiClient.post as any).mockResolvedValueOnce({ data: { version: { id: 1, status: "rejected" } } });
    const store = useReviewStore();
    await store.reject(1, "needs work");
    expect(apiClient.post).toHaveBeenCalledWith("/review/1/reject", { comment: "needs work" });
  });

  it("fetchVersion returns the single enriched version without touching queue", async () => {
    (apiClient.get as any).mockResolvedValueOnce({
      data: {
        version: {
          id: 1,
          page_id: 2,
          page_title: "Getting Started",
          page_slug: "getting-started",
          content_html: "<p>x</p>",
          author_email: "author@example.com",
          submitted_at: "2026-07-05T09:30:00Z",
          status: "pending_review",
        },
      },
    });
    const store = useReviewStore();
    const version = await store.fetchVersion(1);
    expect(apiClient.get).toHaveBeenCalledWith("/review/1");
    expect(version.page_title).toBe("Getting Started");
    expect(store.queue).toHaveLength(0);
  });
});
