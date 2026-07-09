<script setup lang="ts">
import { useRouter } from "vue-router";
import { useAuthStore } from "../stores/auth";

const auth = useAuthStore();
const router = useRouter();

async function handleLogout() {
  await auth.logout();
  router.push("/login");
}
</script>

<template>
  <nav class="border-b px-6 py-3 flex items-center gap-4 text-sm">
    <router-link data-testid="nav-home" to="/" class="font-bold">Knowledge Base</router-link>
    <router-link data-testid="nav-search" to="/search">Search</router-link>
    <router-link v-if="auth.hasRole('editor')" data-testid="nav-editor" to="/editor">Editor</router-link>
    <router-link v-if="auth.hasRole('reviewer')" data-testid="nav-review" to="/review">Review</router-link>
    <template v-if="auth.hasRole('admin')">
      <router-link data-testid="nav-admin-users" to="/admin/users">Users</router-link>
      <router-link data-testid="nav-admin-pages" to="/admin/pages">Pages</router-link>
      <router-link data-testid="nav-admin-failed-searches" to="/admin/failed-searches">Failed Searches</router-link>
      <router-link data-testid="nav-admin-settings" to="/admin/settings">Settings</router-link>
    </template>
    <div class="flex-1"></div>
    <router-link v-if="!auth.isAuthenticated" data-testid="nav-login" to="/login">Log in</router-link>
    <button v-else data-testid="nav-logout" type="button" @click="handleLogout">Log out</button>
  </nav>
</template>
