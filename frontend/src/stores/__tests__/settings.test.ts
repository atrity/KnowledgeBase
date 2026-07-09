import { describe, it, expect, vi, beforeEach } from "vitest";
import { createPinia, setActivePinia } from "pinia";
import { useSettingsStore } from "../settings";
import { apiClient } from "../../api/client";

vi.mock("../../api/client", () => ({
  apiClient: { get: vi.fn(), put: vi.fn() },
}));

describe("settings store", () => {
  beforeEach(() => {
    setActivePinia(createPinia());
    vi.mocked(apiClient.get).mockReset();
    vi.mocked(apiClient.put).mockReset();
  });

  it("defaults to classic and loads the theme from the API", async () => {
    const store = useSettingsStore();
    expect(store.publicTheme).toBe("classic");
    vi.mocked(apiClient.get).mockResolvedValue({ data: { public_theme: "shi" } });
    await store.fetchSiteSettings();
    expect(store.publicTheme).toBe("shi");
  });

  it("falls back to classic when the fetch fails or returns junk", async () => {
    const store = useSettingsStore();
    vi.mocked(apiClient.get).mockRejectedValue(new Error("down"));
    await store.fetchSiteSettings();
    expect(store.publicTheme).toBe("classic");
    vi.mocked(apiClient.get).mockResolvedValue({ data: { public_theme: "neon" } });
    await store.fetchSiteSettings();
    expect(store.publicTheme).toBe("classic");
  });

  it("loads and updates trusted iframe hosts", async () => {
    const store = useSettingsStore();
    expect(store.trustedIframeHosts).toEqual([]);
    vi.mocked(apiClient.get).mockResolvedValue({
      data: { public_theme: "classic", trusted_iframe_hosts: ["scribehow.com"] },
    });
    await store.fetchSiteSettings();
    expect(store.trustedIframeHosts).toEqual(["scribehow.com"]);

    vi.mocked(apiClient.put).mockResolvedValue({ data: {} });
    await store.updateTrustedIframeHosts(["scribehow.com", "loom.com"]);
    expect(apiClient.put).toHaveBeenCalledWith("/settings/site", {
      trusted_iframe_hosts: ["scribehow.com", "loom.com"],
    });
    expect(store.trustedIframeHosts).toEqual(["scribehow.com", "loom.com"]);
  });

  it("updates the theme via PUT", async () => {
    const store = useSettingsStore();
    vi.mocked(apiClient.put).mockResolvedValue({ data: { public_theme: "klevu" } });
    await store.updatePublicTheme("klevu");
    expect(apiClient.put).toHaveBeenCalledWith("/settings/site", { public_theme: "klevu" });
    expect(store.publicTheme).toBe("klevu");
  });
});
