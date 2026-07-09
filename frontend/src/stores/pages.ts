import { defineStore } from "pinia";
import { apiClient } from "../api/client";

export interface PageSummary {
  id: number;
  slug: string;
  title: string;
  parent_id?: number | null;
  tags?: string[];
  meta_title?: string | null;
  meta_description?: string | null;
  status?: string;
}

export interface Category {
  page: PageSummary;
  articleCount: number;
}

export interface PageDetail {
  id: number;
  slug: string;
  title: string;
  meta_title: string | null;
  meta_description: string | null;
  view_count?: number;
}

export interface PageVersionDetail {
  content_html: string;
  created_at?: string;
  reviewed_at?: string | null;
}

interface PagesState {
  tree: PageSummary[];
  allPages: PageSummary[];
  myPages: PageSummary[];
  current: { page: PageDetail; version: PageVersionDetail } | null;
}

export const usePagesStore = defineStore("pages", {
  state: (): PagesState => ({ tree: [], allPages: [], myPages: [], current: null }),
  getters: {
    categories(state): Category[] {
      return state.tree
        .filter((page) => page.parent_id == null)
        .map((page) => ({
          page,
          articleCount: state.tree.filter((p) => p.parent_id === page.id).length,
        }));
    },
  },
  actions: {
    async fetchTree() {
      const response = await apiClient.get("/pages");
      this.tree = response.data.pages;
    },
    async fetchAllPages() {
      const response = await apiClient.get("/pages/all");
      this.allPages = response.data.pages;
    },
    async fetchMyPages() {
      const response = await apiClient.get("/pages/mine");
      this.myPages = response.data.pages;
    },
    async fetchBySlug(slug: string) {
      const response = await apiClient.get(`/pages/${slug}`);
      this.current = { page: response.data.page, version: response.data.version };
    },
    async submitRating(slug: string, score: number) {
      const sessionId = localStorage.getItem("kb_session_id") ?? crypto.randomUUID();
      localStorage.setItem("kb_session_id", sessionId);
      await apiClient.post(`/pages/${slug}/rating`, { score, session_id: sessionId });
    },
    async fetchVersionHistory(pageId: number) {
      const response = await apiClient.get(`/pages/${pageId}/versions`);
      return response.data.versions;
    },
    async fetchPublicVersionHistory(pageId: number) {
      const response = await apiClient.get(`/pages/${pageId}/version-history`);
      return response.data.version_history;
    },
    async rollback(pageId: number, versionId: number) {
      const response = await apiClient.post(`/pages/${pageId}/rollback/${versionId}`);
      return response.data;
    },
  },
});
