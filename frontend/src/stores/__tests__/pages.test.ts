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

  it("categories pairs top-level pages with their child counts", () => {
    const store = usePagesStore();
    store.tree = [
      { id: 1, slug: "install", title: "Install", parent_id: null, meta_description: "How to install" },
      { id: 2, slug: "install-web", title: "Install on web", parent_id: 1, meta_description: null },
      { id: 3, slug: "install-mobile", title: "Install on mobile", parent_id: 1, meta_description: null },
      { id: 4, slug: "faq", title: "FAQ", parent_id: null, meta_description: null },
    ];
    expect(store.categories).toEqual([
      { page: store.tree[0], articleCount: 2 },
      { page: store.tree[3], articleCount: 0 },
    ]);
  });

  it("fetchAllPages populates allPages from the API", async () => {
    (apiClient.get as any).mockResolvedValueOnce({
      data: {
        pages: [
          { id: 1, slug: "intro", title: "Intro", parent_id: null, status: "published" },
          { id: 2, slug: "intro-child", title: "Intro Child", parent_id: 1, status: "draft" },
        ],
      },
    });
    const store = usePagesStore();
    await store.fetchAllPages();
    expect(store.allPages).toHaveLength(2);
    expect(store.allPages[1].status).toBe("draft");
  });

  it("fetchMyPages populates myPages from API", async () => {
    (apiClient.get as any).mockResolvedValueOnce({
      data: { pages: [{ id: 5, slug: "my-page", title: "My Page", parent_id: null, status: "draft" }] },
    });
    const store = usePagesStore();
    await store.fetchMyPages();
    expect(store.myPages).toHaveLength(1);
    expect(store.myPages[0].slug).toBe("my-page");
  });

  it("fetchPublicVersionHistory returns the published/superseded version list", async () => {
    (apiClient.get as any).mockResolvedValueOnce({
      data: {
        version_history: [
          { id: 1, version_number: 2, status: "published", created_at: "2026-07-05T09:00:00Z", published_by: "reviewer@example.com" },
        ],
      },
    });
    const store = usePagesStore();
    const history = await store.fetchPublicVersionHistory(42);
    expect(apiClient.get).toHaveBeenCalledWith("/pages/42/version-history");
    expect(history).toHaveLength(1);
    expect(history[0].published_by).toBe("reviewer@example.com");
  });
});
