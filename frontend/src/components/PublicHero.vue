<script setup lang="ts">
import { ref } from "vue";
import { useRouter } from "vue-router";
import { useAuthStore } from "../stores/auth";

defineProps<{ greeting?: string }>();

const auth = useAuthStore();
const router = useRouter();
const query = ref("");

async function handleLogout() {
  await auth.logout();
  router.push("/login");
}

function handleSearch() {
  router.push({ name: "search", query: { q: query.value } });
}
</script>

<template>
  <header class="bg-blue-600 text-white">
    <nav class="max-w-4xl mx-auto px-6 pt-4 flex items-center gap-4 text-sm text-blue-100">
      <router-link to="/" class="font-bold text-white">Knowledge Base</router-link>
      <div class="flex-1"></div>
      <router-link v-if="auth.hasRole('editor')" data-testid="hero-editor" to="/editor" class="hover:text-white">Editor</router-link>
      <router-link v-if="auth.hasRole('reviewer')" data-testid="hero-review" to="/review" class="hover:text-white">Review</router-link>
      <router-link v-if="auth.hasRole('admin')" data-testid="hero-admin-users" to="/admin/users" class="hover:text-white">Admin</router-link>
      <router-link v-if="!auth.isAuthenticated" data-testid="hero-login" to="/login" class="hover:text-white">Log in</router-link>
      <button v-else data-testid="hero-logout" type="button" class="hover:text-white" @click="handleLogout">Log out</button>
    </nav>
    <div class="max-w-4xl mx-auto px-6 pt-6 pb-10">
      <h1 v-if="greeting" class="text-3xl font-bold mb-6">{{ greeting }}</h1>
      <form data-testid="hero-search-form" class="flex" @submit.prevent="handleSearch">
        <input
          data-testid="hero-search-input"
          v-model="query"
          type="search"
          placeholder="Search for articles"
          class="flex-1 rounded-l px-4 py-3 text-gray-900 bg-white"
        />
        <button type="submit" class="bg-blue-700 rounded-r px-4" aria-label="Search">🔍</button>
      </form>
    </div>
  </header>
</template>
