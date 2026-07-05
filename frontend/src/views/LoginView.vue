<script setup lang="ts">
import { ref } from "vue";
import { useRouter } from "vue-router";
import { useAuthStore } from "../stores/auth";

const email = ref("");
const password = ref("");
const error = ref("");
const auth = useAuthStore();
const router = useRouter();

function landingRouteForRoles(): string {
  if (auth.hasRole("admin")) return "/admin";
  if (auth.hasRole("reviewer")) return "/review";
  if (auth.hasRole("editor")) return "/editor";
  return "/";
}

async function handleSubmit() {
  error.value = "";
  try {
    await auth.login(email.value, password.value);
    router.push(landingRouteForRoles());
  } catch {
    error.value = "Invalid email or password";
  }
}
</script>

<template>
  <main class="max-w-sm mx-auto mt-16 p-6">
    <h1 class="text-xl font-bold mb-4">Log in</h1>
    <form class="flex flex-col gap-3" @submit.prevent="handleSubmit">
      <input v-model="email" type="email" placeholder="Email" class="border rounded px-3 py-2" required />
      <input v-model="password" type="password" placeholder="Password" class="border rounded px-3 py-2" required />
      <p v-if="error" class="text-red-600 text-sm">{{ error }}</p>
      <button type="submit" class="bg-blue-600 text-white rounded px-3 py-2">Log in</button>
    </form>
  </main>
</template>
