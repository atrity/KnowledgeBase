<script setup lang="ts">
import { onMounted, ref } from "vue";
import { useAdminStore } from "../stores/admin";

const adminStore = useAdminStore();
const newEmail = ref("");
const newPassword = ref("");
const newRoles = ref<string[]>([]);
const availableRoles = ["editor", "reviewer", "admin"];

onMounted(() => {
  adminStore.fetchUsers();
  adminStore.fetchPageMetrics();
  adminStore.fetchFailedSearches();
});

async function handleCreateUser() {
  await adminStore.createUser(newEmail.value, newPassword.value, newRoles.value);
  newEmail.value = "";
  newPassword.value = "";
  newRoles.value = [];
}
</script>

<template>
  <main class="p-8 max-w-4xl mx-auto flex flex-col gap-10">
    <section>
      <h1 class="text-2xl font-bold mb-4">Users</h1>
      <form class="flex gap-2 items-end mb-6" @submit.prevent="handleCreateUser">
        <input v-model="newEmail" placeholder="Email" class="border rounded px-3 py-2" required />
        <input v-model="newPassword" type="password" placeholder="Password" class="border rounded px-3 py-2" required />
        <label v-for="role in availableRoles" :key="role" class="flex items-center gap-1 text-sm">
          <input type="checkbox" :value="role" v-model="newRoles" /> {{ role }}
        </label>
        <button type="submit" class="bg-blue-600 text-white rounded px-4 py-2">Create User</button>
      </form>
      <table class="w-full text-left border-collapse">
        <thead>
          <tr class="border-b">
            <th class="py-2">Email</th>
            <th>Roles</th>
            <th>Active</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="user in adminStore.users" :key="user.id" class="border-b">
            <td class="py-2">{{ user.email }}</td>
            <td>{{ user.roles.join(", ") }}</td>
            <td>{{ user.is_active ? "Yes" : "No" }}</td>
          </tr>
        </tbody>
      </table>
    </section>

    <section>
      <h2 class="text-xl font-bold mb-4">Page Metrics</h2>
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
    </section>

    <section>
      <h2 class="text-xl font-bold mb-4">Failed Searches</h2>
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
            <td>{{ row.last_searched_at }}</td>
          </tr>
        </tbody>
      </table>
    </section>
  </main>
</template>
