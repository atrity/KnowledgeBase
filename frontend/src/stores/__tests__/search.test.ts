import { describe, it, expect, vi, beforeEach } from "vitest";
import { createPinia, setActivePinia } from "pinia";
import { useSearchStore } from "../search";
import { apiClient } from "../../api/client";

vi.mock("../../api/client", async () => {
  const actual = await vi.importActual<typeof import("../../api/client")>("../../api/client");
  return { ...actual, apiClient: { get: vi.fn() } };
});

describe("search store", () => {
  beforeEach(() => setActivePinia(createPinia()));

  it("populates results from the search API", async () => {
    (apiClient.get as any).mockResolvedValueOnce({ data: { results: [{ id: 1, slug: "intro", title: "Intro" }] } });
    const store = useSearchStore();
    await store.search("intro");
    expect(store.results).toHaveLength(1);
    expect(store.query).toBe("intro");
  });
});
