<script setup lang="ts">
import { useAuthStore } from "../../stores/auth";

const auth = useAuthStore();
</script>

<template>
  <header class="bg-slate-900 text-white">
    <div class="max-w-6xl mx-auto px-6 py-4 flex items-center gap-6">
      <router-link to="/" class="font-bold text-lg tracking-tight">Knowledge Base</router-link>
      <div class="flex-1"></div>
      <nav class="flex gap-5 text-sm text-slate-300">
        <router-link to="/search" class="hover:text-white">Search</router-link>
        <router-link v-if="!auth.isAuthenticated" to="/login" class="hover:text-white">Log in</router-link>
      </nav>
    </div>
  </header>
</template>
