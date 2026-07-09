<script setup lang="ts">
defineOptions({ name: "AdminSettingsView" });
import { onMounted, ref } from "vue";
import { useSettingsStore, type PublicTheme } from "../stores/settings";

const settingsStore = useSettingsStore();
const selected = ref<PublicTheme>("classic");
const saved = ref(false);
const error = ref("");

const themeOptions: { value: PublicTheme; label: string; description: string }[] = [
  { value: "classic", label: "Current", description: "The existing hero + category card design." },
  { value: "klevu", label: "Klevu-style", description: "Dark top nav, large hero, icon card grid." },
  { value: "shi", label: "SHI-style", description: "Left sidebar navigation with expandable categories." },
];

onMounted(async () => {
  await settingsStore.fetchSiteSettings();
  selected.value = settingsStore.publicTheme;
});

async function save() {
  saved.value = false;
  error.value = "";
  try {
    await settingsStore.updatePublicTheme(selected.value);
    saved.value = true;
  } catch {
    error.value = "Failed to save the theme.";
  }
}
</script>

<template>
  <main class="p-8 max-w-3xl mx-auto flex flex-col gap-4">
    <h1 class="text-2xl font-bold">Site Settings</h1>
    <h2 class="text-lg font-semibold">Public interface</h2>
    <p class="text-sm text-gray-600">Choose which design public visitors see.</p>
    <label
      v-for="option in themeOptions"
      :key="option.value"
      class="flex items-start gap-3 border rounded-lg p-4 cursor-pointer"
      :class="{ 'border-blue-600 bg-blue-50': selected === option.value }"
    >
      <input
        type="radio"
        name="public-theme"
        :value="option.value"
        v-model="selected"
        :data-testid="`admin-theme-${option.value}`"
        class="mt-1"
      />
      <span class="flex-1">
        <span class="font-semibold block">{{ option.label }}</span>
        <span class="text-sm text-gray-600 block">{{ option.description }}</span>
      </span>
      <a
        :href="`/preview/${option.value}`"
        target="_blank"
        rel="noopener"
        class="text-sm text-blue-600 hover:underline"
        @click.stop
      >
        Preview ↗
      </a>
    </label>
    <p v-if="error" class="text-red-700">{{ error }}</p>
    <p v-if="saved" data-testid="admin-theme-saved-message" class="text-green-700">Theme saved.</p>
    <div>
      <button type="button" data-testid="admin-theme-save" class="bg-blue-600 text-white rounded px-4 py-2" @click="save">
        Save
      </button>
    </div>
  </main>
</template>
