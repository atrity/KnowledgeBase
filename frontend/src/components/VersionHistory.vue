<script setup lang="ts">
import { computed } from "vue";
import { formatDateTime } from "../utils/dateFormat";
import { useAuthStore } from "../stores/auth";

interface VersionSummary {
  id: number;
  version_number: number;
  status: string;
  created_at: string;
  published_by: string | null;
}

defineProps<{ versions: VersionSummary[] }>();
const emit = defineEmits<{ (e: "rollback", versionId: number): void }>();

const authStore = useAuthStore();
const canRollback = computed(() => authStore.hasRole("reviewer") || authStore.hasRole("admin"));
</script>

<template>
  <ul class="flex flex-col gap-2">
    <li v-for="version in versions" :key="version.id" class="flex justify-between border-b py-2">
      <span>
        v{{ version.version_number }} — {{ version.status }} ({{ formatDateTime(version.created_at) }})<template
          v-if="version.published_by"
        > — published by {{ version.published_by }}</template>
      </span>
      <button
        v-if="version.status === 'superseded' && canRollback"
        :data-testid="`rollback-${version.id}`"
        type="button"
        class="text-blue-600 hover:underline"
        @click="emit('rollback', version.id)"
      >
        Roll back to this version
      </button>
    </li>
  </ul>
</template>
