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
});
