<script setup lang="ts">
import NavBar from "./components/NavBar.vue";
</script>

<template>
  <div class="min-h-screen bg-white text-gray-900">
    <NavBar />
    <router-view />
  </div>
</template>
