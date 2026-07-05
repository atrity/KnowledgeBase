import { defineStore } from "pinia";
import { apiClient } from "../api/client";

interface CreatePagePayload {
  slug: string;
  title: string;
  content_html: string;
  parent_id?: number | null;
  meta_title?: string;
  meta_description?: string;
}

interface UpdatePageDetailsPayload {
  title: string;
  slug: string;
  parent_id: number | null;
  meta_title?: string;
  meta_description?: string;
}

export const useEditorStore = defineStore("editor", {
  state: () => ({ currentPageId: null as number | null }),
  actions: {
    async createPage(payload: CreatePagePayload) {
      const response = await apiClient.post("/pages", payload);
      this.currentPageId = response.data.page.id;
      return response.data;
    },
    async updateDraft(pageId: number, contentHtml: string) {
      const response = await apiClient.put(`/pages/${pageId}/draft`, { content_html: contentHtml });
      return response.data;
    },
    async submitForReview(pageId: number) {
      const response = await apiClient.post(`/pages/${pageId}/submit`);
      return response.data;
    },
    async fetchVersions(pageId: number) {
      const response = await apiClient.get(`/pages/${pageId}/versions`);
      return response.data.versions;
    },
    async createDraftFromPublished(pageId: number) {
      const response = await apiClient.post(`/pages/${pageId}/new-draft`);
      return response.data.version;
    },
    async updatePageDetails(pageId: number, payload: UpdatePageDetailsPayload) {
      const response = await apiClient.put(`/pages/${pageId}`, payload);
      return response.data;
    },
  },
});
