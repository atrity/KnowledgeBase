import { defineStore } from "pinia";
import { apiClient } from "../api/client";

export interface PendingVersion {
  id: number;
  content_html: string;
  page_id: number;
  page_title: string;
  page_slug: string;
  author_email: string;
  submitted_at: string | null;
  status: string;
}

export const useReviewStore = defineStore("review", {
  state: () => ({ queue: [] as PendingVersion[] }),
  actions: {
    async fetchQueue() {
      const response = await apiClient.get("/review/queue");
      this.queue = response.data.queue;
    },
    async fetchVersion(versionId: number): Promise<PendingVersion> {
      const response = await apiClient.get(`/review/${versionId}`);
      return response.data.version;
    },
    async reject(versionId: number, comment: string) {
      const response = await apiClient.post(`/review/${versionId}/reject`, { comment });
      return response.data;
    },
    async editReject(versionId: number, contentHtml: string, comment: string) {
      const response = await apiClient.post(`/review/${versionId}/edit-reject`, {
        content_html: contentHtml,
        comment,
      });
      return response.data;
    },
    async editPublish(versionId: number, contentHtml?: string) {
      const response = await apiClient.post(`/review/${versionId}/edit-publish`, {
        content_html: contentHtml,
      });
      return response.data;
    },
  },
});
