<script setup lang="ts">
import { onMounted } from "vue";
import { useAdminStore } from "../stores/admin";
import { formatDateTime } from "../utils/dateFormat";

const adminStore = useAdminStore();

onMounted(() => adminStore.fetchFailedSearches());
</script>

<template>
  <main class="p-8 max-w-4xl mx-auto">
    <h1 class="text-2xl font-bold mb-4">Failed Searches</h1>
    <table class="w-full text-left border-collapse">
      <thead>
        <tr class="border-b">
          <th class="py-2">Query</th>
          <th>Frequency</th>
          <th>Last Searched</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="row in adminStore.failedSearches" :key="row.query_text" class="border-b">
          <td class="py-2">{{ row.query_text }}</td>
          <td>{{ row.frequency }}</td>
          <td>{{ formatDateTime(row.last_searched_at) }}</td>
        </tr>
      </tbody>
    </table>
  </main>
</template>
