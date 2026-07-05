import { describe, it, expect, vi, beforeEach } from "vitest";
import { createPinia, setActivePinia } from "pinia";
import { useAdminStore } from "../admin";
import { apiClient } from "../../api/client";

vi.mock("../../api/client", async () => {
  const actual = await vi.importActual<typeof import("../../api/client")>("../../api/client");
  return { ...actual, apiClient: { get: vi.fn(), post: vi.fn(), patch: vi.fn() } };
});

describe("admin store", () => {
  beforeEach(() => setActivePinia(createPinia()));

  it("fetchUsers populates the users list", async () => {
    (apiClient.get as any).mockResolvedValueOnce({ data: { users: [{ id: 1, email: "a@example.com", roles: [] }] } });
    const store = useAdminStore();
    await store.fetchUsers();
    expect(store.users).toHaveLength(1);
  });

  it("fetchFailedSearches populates the failed search report", async () => {
    (apiClient.get as any).mockResolvedValueOnce({
      data: { failed_searches: [{ query_text: "gap", frequency: 3, last_searched_at: "2026-01-01" }] },
    });
    const store = useAdminStore();
    await store.fetchFailedSearches();
    expect(store.failedSearches[0].query_text).toBe("gap");
  });

  it("updateUser patches the user and refetches the list", async () => {
    (apiClient.patch as any).mockResolvedValueOnce({ data: { id: 1, email: "new@example.com", is_active: true, roles: [] } });
    (apiClient.get as any).mockResolvedValueOnce({ data: { users: [{ id: 1, email: "new@example.com", is_active: true, roles: [] }] } });
    const store = useAdminStore();
    await store.updateUser(1, { email: "new@example.com" });
    expect(apiClient.patch).toHaveBeenCalledWith("/admin/users/1", { email: "new@example.com" });
    expect(store.users[0].email).toBe("new@example.com");
  });
});
