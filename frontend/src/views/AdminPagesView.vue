<script setup lang="ts">
import { onMounted } from "vue";
import { useAdminStore } from "../stores/admin";

const adminStore = useAdminStore();

onMounted(() => adminStore.fetchPageMetrics());
</script>

<template>
  <main class="p-8 max-w-4xl mx-auto">
    <h1 class="text-2xl font-bold mb-4">Page Metrics</h1>
    <table class="w-full text-left border-collapse">
      <thead>
        <tr class="border-b">
          <th class="py-2">Page</th>
          <th>Views</th>
          <th>Avg Rating</th>
          <th>Rating Count</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="metric in adminStore.pageMetrics" :key="metric.slug" class="border-b">
          <td class="py-2">{{ metric.title }}</td>
          <td>{{ metric.view_count }}</td>
          <td>{{ metric.average_rating?.toFixed(1) ?? "-" }}</td>
          <td>{{ metric.rating_count }}</td>
        </tr>
      </tbody>
    </table>
  </main>
</template>
