<script setup lang="ts">
defineOptions({ name: "PageView" });
import { computed } from "vue";
import { useRoute } from "vue-router";
import { useSettingsStore } from "../stores/settings";
import { resolveTheme } from "../themes/registry";

const route = useRoute();
const settingsStore = useSettingsStore();
const theme = computed(() => resolveTheme((route.params.theme as string) || settingsStore.publicTheme));
</script>

<template>
  <component :is="theme.page" />
</template>
