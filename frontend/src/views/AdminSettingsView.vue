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

const hosts = ref<string[]>([]);
const newHost = ref("");
const hostError = ref("");
const hostsSaved = ref(false);
const HOSTNAME_RE = /^[a-z0-9-]{1,63}(\.[a-z0-9-]{1,63})+$/;

onMounted(async () => {
  await settingsStore.fetchSiteSettings();
  selected.value = settingsStore.publicTheme;
  hosts.value = [...settingsStore.trustedIframeHosts];
});

function addHost() {
  const host = newHost.value.trim().toLowerCase();
  hostError.value = "";
  if (!HOSTNAME_RE.test(host)) {
    hostError.value = "Enter a bare hostname like scribehow.com (no https:// or path).";
    return;
  }
  if (!hosts.value.includes(host)) {
    hosts.value.push(host);
  }
  newHost.value = "";
}

function removeHost(host: string) {
  hosts.value = hosts.value.filter((h) => h !== host);
}

async function saveHosts() {
  hostsSaved.value = false;
  hostError.value = "";
  try {
    await settingsStore.updateTrustedIframeHosts(hosts.value);
    hostsSaved.value = true;
  } catch {
    hostError.value = "Failed to save trusted hosts.";
  }
}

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

    <h2 class="text-lg font-semibold mt-8">Trusted embed hosts</h2>
    <p class="text-sm text-gray-600">
      Iframe embeds are only allowed from these sites. YouTube and Vimeo are always trusted.
    </p>
    <div class="flex flex-wrap gap-2">
      <span class="text-xs bg-gray-100 text-gray-600 rounded-full px-3 py-1">youtube.com (built-in)</span>
      <span class="text-xs bg-gray-100 text-gray-600 rounded-full px-3 py-1">vimeo.com (built-in)</span>
      <span
        v-for="host in hosts"
        :key="host"
        class="text-xs bg-blue-50 text-blue-800 rounded-full px-3 py-1 flex items-center gap-2"
      >
        {{ host }}
        <button type="button" :data-testid="`admin-host-remove-${host}`" class="text-blue-800 hover:text-red-700" @click="removeHost(host)">✕</button>
      </span>
    </div>
    <div class="flex gap-2">
      <input
        v-model="newHost"
        data-testid="admin-host-input"
        type="text"
        placeholder="e.g. scribehow.com"
        class="border rounded px-3 py-1.5 text-sm"
        @keydown.enter.prevent="addHost"
      />
      <button type="button" data-testid="admin-host-add" class="border rounded px-3 py-1.5 text-sm hover:bg-gray-50" @click="addHost">Add</button>
      <button type="button" data-testid="admin-hosts-save" class="bg-blue-600 text-white rounded px-4 py-1.5 text-sm" @click="saveHosts">Save hosts</button>
    </div>
    <p v-if="hostError" class="text-red-700 text-sm">{{ hostError }}</p>
    <p v-if="hostsSaved" data-testid="admin-hosts-saved-message" class="text-green-700 text-sm">Trusted hosts saved.</p>
  </main>
</template>
