import { describe, it, expect, vi, beforeEach } from "vitest";
import { createPinia, setActivePinia } from "pinia";
import { usePagesStore } from "../pages";
import { apiClient } from "../../api/client";

vi.mock("../../api/client", async () => {
  const actual = await vi.importActual<typeof import("../../api/client")>("../../api/client");
  return { ...actual, apiClient: { get: vi.fn(), post: vi.fn() } };
});

describe("pages store", () => {
  beforeEach(() => setActivePinia(createPinia()));

  it("fetchTree populates the tree from the API", async () => {
    (apiClient.get as any).mockResolvedValueOnce({ data: { pages: [{ id: 1, slug: "intro", title: "Intro" }] } });
    const store = usePagesStore();
    await store.fetchTree();
    expect(store.tree).toHaveLength(1);
    expect(store.tree[0].slug).toBe("intro");
  });

  it("fetchBySlug populates current page and version", async () => {
    (apiClient.get as any).mockResolvedValueOnce({
      data: { page: { id: 1, slug: "intro", title: "Intro", meta_title: null, meta_description: null }, version: { content_html: "<p>hi</p>" } },
    });
    const store = usePagesStore();
    await store.fetchBySlug("intro");
    expect(store.current?.page.slug).toBe("intro");
    expect(store.current?.version.content_html).toBe("<p>hi</p>");
  });
});
