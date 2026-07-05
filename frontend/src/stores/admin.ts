import { defineStore } from "pinia";
import { apiClient } from "../api/client";

interface AdminUser {
  id: number;
  email: string;
  is_active: boolean;
  roles: string[];
}

interface PageMetric {
  slug: string;
  title: string;
  view_count: number;
  rating_count: number;
  average_rating: number | null;
}

interface FailedSearch {
  query_text: string;
  frequency: number;
  last_searched_at: string;
}

export const useAdminStore = defineStore("admin", {
  state: () => ({
    users: [] as AdminUser[],
    pageMetrics: [] as PageMetric[],
    failedSearches: [] as FailedSearch[],
  }),
  actions: {
    async fetchUsers() {
      const response = await apiClient.get("/admin/users");
      this.users = response.data.users;
    },
    async createUser(email: string, password: string, roles: string[]) {
      await apiClient.post("/admin/users", { email, password, roles });
      await this.fetchUsers();
    },
    async updateUser(userId: number, payload: { email?: string; password?: string; is_active?: boolean }) {
      await apiClient.patch(`/admin/users/${userId}`, payload);
      await this.fetchUsers();
    },
    async updateRoles(userId: number, roles: string[]) {
      await apiClient.patch(`/admin/users/${userId}/roles`, { roles });
      await this.fetchUsers();
    },
    async deactivateUser(userId: number) {
      await apiClient.patch(`/admin/users/${userId}/deactivate`);
      await this.fetchUsers();
    },
    async fetchPageMetrics() {
      const response = await apiClient.get("/admin/reports/pages");
      this.pageMetrics = response.data.pages;
    },
    async fetchFailedSearches() {
      const response = await apiClient.get("/admin/reports/failed-searches");
      this.failedSearches = response.data.failed_searches;
    },
  },
});
