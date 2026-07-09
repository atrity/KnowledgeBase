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
});
