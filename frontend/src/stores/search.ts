import { defineStore } from "pinia";
import { apiClient } from "../api/client";
import type { PageSummary } from "./pages";

interface SearchState {
  results: PageSummary[];
  query: string;
}

export const useSearchStore = defineStore("search", {
  state: (): SearchState => ({ results: [], query: "" }),
  actions: {
    async search(query: string) {
      this.query = query;
      const response = await apiClient.get("/pages/search", { params: { q: query } });
      this.results = response.data.results;
    },
  },
});
