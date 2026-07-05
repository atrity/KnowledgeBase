import { describe, it, expect, vi, beforeEach } from "vitest";
import { createPinia, setActivePinia } from "pinia";
import { useAuthStore } from "../auth";
import { apiClient } from "../../api/client";

vi.mock("../../api/client", async () => {
  const actual = await vi.importActual<typeof import("../../api/client")>("../../api/client");
  return {
    ...actual,
    apiClient: { post: vi.fn(), get: vi.fn() },
  };
});

describe("auth store", () => {
  beforeEach(() => {
    setActivePinia(createPinia());
  });

  it("stores the access token and user on successful login", async () => {
    (apiClient.post as any).mockResolvedValueOnce({ data: { access_token: "tok123" } });
    (apiClient.get as any).mockResolvedValueOnce({ data: { id: 1, email: "user@example.com", roles: [] } });
    const store = useAuthStore();
    await store.login("user@example.com", "pw");
    expect(store.accessToken).toBe("tok123");
    expect(store.isAuthenticated).toBe(true);
  });

  it("hasRole reflects roles fetched after login", () => {
    const store = useAuthStore();
    store.roles = ["editor", "reviewer"];
    expect(store.hasRole("reviewer")).toBe(true);
    expect(store.hasRole("admin")).toBe(false);
  });

  it("login fetches and populates roles from /auth/me", async () => {
    (apiClient.post as any).mockResolvedValueOnce({ data: { access_token: "tok123" } });
    (apiClient.get as any).mockResolvedValueOnce({ data: { id: 1, email: "user@example.com", roles: ["editor"] } });
    const store = useAuthStore();
    await store.login("user@example.com", "pw");
    expect(store.roles).toEqual(["editor"]);
  });
});
