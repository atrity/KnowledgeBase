import type { Component } from "vue";
import ClassicHome from "./classic/ClassicHome.vue";
import ClassicPage from "./classic/ClassicPage.vue";

export interface ThemeComponents {
  home: Component;
  page: Component;
}

export const themeRegistry: Record<string, ThemeComponents> = {
  classic: { home: ClassicHome, page: ClassicPage },
};

export function resolveTheme(name: string | null | undefined): ThemeComponents {
  return (name && themeRegistry[name]) || themeRegistry.classic;
}
