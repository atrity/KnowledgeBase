import { defineStore } from "pinia";
import { apiClient } from "../api/client";

export type PublicTheme = "classic" | "klevu" | "shi";
export const PUBLIC_THEMES: PublicTheme[] = ["classic", "klevu", "shi"];

export const useSettingsStore = defineStore("settings", {
  state: () => ({ publicTheme: "classic" as PublicTheme, trustedIframeHosts: [] as string[] }),
  actions: {
    async fetchSiteSettings() {
      try {
        const response = await apiClient.get("/settings/site");
        const theme = response.data.public_theme;
        this.publicTheme = PUBLIC_THEMES.includes(theme) ? theme : "classic";
        this.trustedIframeHosts = Array.isArray(response.data.trusted_iframe_hosts)
          ? response.data.trusted_iframe_hosts
          : [];
      } catch {
        this.publicTheme = "classic";
      }
    },
    async updatePublicTheme(theme: PublicTheme) {
      await apiClient.put("/settings/site", { public_theme: theme });
      this.publicTheme = theme;
    },
    async updateTrustedIframeHosts(hosts: string[]) {
      await apiClient.put("/settings/site", { trusted_iframe_hosts: hosts });
      this.trustedIframeHosts = hosts;
    },
  },
});
