<script setup lang="ts">
import { onMounted } from "vue";
import { useRoute } from "vue-router";
import NavBar from "./components/NavBar.vue";
import { useSettingsStore } from "./stores/settings";

const route = useRoute();
const settingsStore = useSettingsStore();
onMounted(() => settingsStore.fetchSiteSettings());
</script>

<template>
  <div class="min-h-screen bg-white text-gray-900">
    <NavBar v-if="!route.meta.public" />
    <router-view />
  </div>
</template>
