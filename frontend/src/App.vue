<script setup lang="ts">
import { useRoute } from "vue-router";
import NavBar from "./components/NavBar.vue";

const route = useRoute();
</script>

<template>
  <div class="min-h-screen bg-white text-gray-900">
    <NavBar v-if="!route.meta.public" />
    <router-view />
  </div>
</template>
