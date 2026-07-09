import { describe, it, expect, vi, beforeEach } from "vitest";
import { mount, flushPromises } from "@vue/test-utils";
import { createPinia, setActivePinia } from "pinia";
import AdminSettingsView from "../AdminSettingsView.vue";
import { useSettingsStore } from "../../stores/settings";

describe("AdminSettingsView", () => {
  beforeEach(() => setActivePinia(createPinia()));

  it("saves the selected theme", async () => {
    const settingsStore = useSettingsStore();
    vi.spyOn(settingsStore, "fetchSiteSettings").mockResolvedValue();
    const updateSpy = vi.spyOn(settingsStore, "updatePublicTheme").mockResolvedValue();

    const wrapper = mount(AdminSettingsView);
    await flushPromises();
    await wrapper.find('[data-testid="admin-theme-shi"]').setValue(true);
    await wrapper.find('[data-testid="admin-theme-save"]').trigger("click");
    await flushPromises();

    expect(updateSpy).toHaveBeenCalledWith("shi");
    expect(wrapper.find('[data-testid="admin-theme-saved-message"]').exists()).toBe(true);
  });

  it("adds, removes, and saves trusted embed hosts", async () => {
    const settingsStore = useSettingsStore();
    settingsStore.trustedIframeHosts = ["loom.com"];
    vi.spyOn(settingsStore, "fetchSiteSettings").mockResolvedValue();
    const updateSpy = vi.spyOn(settingsStore, "updateTrustedIframeHosts").mockResolvedValue();

    const wrapper = mount(AdminSettingsView);
    await flushPromises();

    await wrapper.find('[data-testid="admin-host-input"]').setValue("ScribeHow.com");
    await wrapper.find('[data-testid="admin-host-add"]').trigger("click");
    await wrapper.find('[data-testid="admin-host-remove-loom.com"]').trigger("click");
    await wrapper.find('[data-testid="admin-hosts-save"]').trigger("click");
    await flushPromises();

    expect(updateSpy).toHaveBeenCalledWith(["scribehow.com"]);
    expect(wrapper.find('[data-testid="admin-hosts-saved-message"]').exists()).toBe(true);
  });
});
