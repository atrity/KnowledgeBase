import { defineStore } from "pinia";
import { apiClient, setAccessToken } from "../api/client";

interface AuthState {
  user: { id: number; email: string } | null;
  roles: string[];
  accessToken: string | null;
}

export const useAuthStore = defineStore("auth", {
  state: (): AuthState => ({ user: null, roles: [], accessToken: null }),
  getters: {
    isAuthenticated: (state) => !!state.accessToken,
  },
  actions: {
    async login(email: string, password: string) {
      const response = await apiClient.post("/auth/login", { email, password });
      this.accessToken = response.data.access_token;
      setAccessToken(this.accessToken);
      this.user = { id: 0, email };
      await this.fetchCurrentUserRoles();
    },
    async fetchCurrentUserRoles() {
      const response = await apiClient.get("/auth/me");
      this.user = { id: response.data.id, email: response.data.email };
      this.roles = response.data.roles;
    },
    async logout() {
      await apiClient.post("/auth/logout");
      this.accessToken = null;
      this.roles = [];
      this.user = null;
      setAccessToken(null);
    },
    hasRole(role: string): boolean {
      return this.roles.includes(role);
    },
  },
});
