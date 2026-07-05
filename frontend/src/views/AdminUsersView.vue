<script setup lang="ts">
import { onMounted, ref, reactive } from "vue";
import { useAdminStore } from "../stores/admin";

const adminStore = useAdminStore();
const newEmail = ref("");
const newPassword = ref("");
const newRoles = ref<string[]>([]);
const availableRoles = ["editor", "reviewer", "admin"];

const editingUserId = ref<number | null>(null);
const editForm = reactive({ email: "", password: "", is_active: true });

onMounted(() => {
  adminStore.fetchUsers();
});

async function handleCreateUser() {
  await adminStore.createUser(newEmail.value, newPassword.value, newRoles.value);
  newEmail.value = "";
  newPassword.value = "";
  newRoles.value = [];
}

function startEdit(user: { id: number; email: string; is_active: boolean }) {
  editingUserId.value = user.id;
  editForm.email = user.email;
  editForm.password = "";
  editForm.is_active = user.is_active;
}

function cancelEdit() {
  editingUserId.value = null;
}

async function saveEdit(userId: number) {
  await adminStore.updateUser(userId, {
    email: editForm.email,
    ...(editForm.password ? { password: editForm.password } : {}),
    is_active: editForm.is_active,
  });
  editingUserId.value = null;
}
</script>

<template>
  <main class="p-8 max-w-4xl mx-auto">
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
          <th></th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="user in adminStore.users" :key="user.id" class="border-b">
          <template v-if="editingUserId === user.id">
            <td class="py-2">
              <input :data-testid="`email-input-${user.id}`" v-model="editForm.email" class="border rounded px-2 py-1" />
            </td>
            <td>{{ user.roles.join(", ") }}</td>
            <td>
              <input
                :data-testid="`active-checkbox-${user.id}`"
                type="checkbox"
                v-model="editForm.is_active"
              />
            </td>
            <td class="flex gap-2 items-center">
              <input
                :data-testid="`password-input-${user.id}`"
                v-model="editForm.password"
                type="password"
                placeholder="Leave blank to keep"
                class="border rounded px-2 py-1"
              />
              <button :data-testid="`save-user-${user.id}`" type="button" class="text-green-600" @click="saveEdit(user.id)">
                Save
              </button>
              <button type="button" class="text-gray-600" @click="cancelEdit">Cancel</button>
            </td>
          </template>
          <template v-else>
            <td class="py-2">{{ user.email }}</td>
            <td>{{ user.roles.join(", ") }}</td>
            <td>{{ user.is_active ? "Yes" : "No" }}</td>
            <td>
              <button :data-testid="`edit-user-${user.id}`" type="button" class="text-blue-600" @click="startEdit(user)">
                Edit
              </button>
            </td>
          </template>
        </tr>
      </tbody>
    </table>
  </main>
</template>
