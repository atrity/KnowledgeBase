import { describe, it, expect, vi, beforeEach } from "vitest";
import { createPinia, setActivePinia } from "pinia";
import { useEditorStore } from "../editor";
import { apiClient } from "../../api/client";

vi.mock("../../api/client", async () => {
  const actual = await vi.importActual<typeof import("../../api/client")>("../../api/client");
  return { ...actual, apiClient: { get: vi.fn(), post: vi.fn(), put: vi.fn() } };
});

describe("editor store", () => {
  beforeEach(() => setActivePinia(createPinia()));

  it("createPage passes parent_id through to the API", async () => {
    (apiClient.post as any).mockResolvedValueOnce({ data: { page: { id: 5 } } });
    const store = useEditorStore();
    await store.createPage({ slug: "child", title: "Child", content_html: "<p>hi</p>", parent_id: 3 });
    expect(apiClient.post).toHaveBeenCalledWith("/pages", expect.objectContaining({ parent_id: 3 }));
  });

  it("fetchVersions returns the versions array", async () => {
    (apiClient.get as any).mockResolvedValueOnce({ data: { versions: [{ id: 1, status: "draft" }] } });
    const store = useEditorStore();
    const versions = await store.fetchVersions(7);
    expect(apiClient.get).toHaveBeenCalledWith("/pages/7/versions");
    expect(versions).toEqual([{ id: 1, status: "draft" }]);
  });

  it("createDraftFromPublished posts to the new-draft endpoint", async () => {
    (apiClient.post as any).mockResolvedValueOnce({ data: { version: { id: 9, status: "draft", content_html: "<p>v1</p>" } } });
    const store = useEditorStore();
    const version = await store.createDraftFromPublished(7);
    expect(apiClient.post).toHaveBeenCalledWith("/pages/7/new-draft");
    expect(version.content_html).toBe("<p>v1</p>");
  });

  it("updatePageDetails PUTs the metadata payload to /pages/{id}", async () => {
    (apiClient.put as any).mockResolvedValueOnce({ data: { page: { id: 7, title: "Updated" } } });
    const store = useEditorStore();
    const result = await store.updatePageDetails(7, {
      title: "Updated",
      slug: "updated-slug",
      parent_id: 3,
      meta_title: "Meta",
      meta_description: "Desc",
    });
    expect(apiClient.put).toHaveBeenCalledWith("/pages/7", {
      title: "Updated",
      slug: "updated-slug",
      parent_id: 3,
      meta_title: "Meta",
      meta_description: "Desc",
    });
    expect(result.page.title).toBe("Updated");
  });
});
