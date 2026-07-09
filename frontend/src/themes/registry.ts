import type { Component } from "vue";
import ClassicHome from "./classic/ClassicHome.vue";
import ClassicPage from "./classic/ClassicPage.vue";
import KlevuHome from "./klevu/KlevuHome.vue";
import KlevuPage from "./klevu/KlevuPage.vue";
import ShiHome from "./shi/ShiHome.vue";
import ShiPage from "./shi/ShiPage.vue";

export interface ThemeComponents {
  home: Component;
  page: Component;
}

export const themeRegistry: Record<string, ThemeComponents> = {
  classic: { home: ClassicHome, page: ClassicPage },
  klevu: { home: KlevuHome, page: KlevuPage },
  shi: { home: ShiHome, page: ShiPage },
};

export function resolveTheme(name: string | null | undefined): ThemeComponents {
  return (name && themeRegistry[name]) || themeRegistry.classic;
}
