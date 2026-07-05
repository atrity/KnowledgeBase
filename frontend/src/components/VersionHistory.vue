<script setup lang="ts">
import { formatDateTime } from "../utils/dateFormat";

interface VersionSummary {
  id: number;
  version_number: number;
  status: string;
  created_at: string;
}

defineProps<{ versions: VersionSummary[] }>();
const emit = defineEmits<{ (e: "rollback", versionId: number): void }>();
</script>

<template>
  <ul class="flex flex-col gap-2">
    <li v-for="version in versions" :key="version.id" class="flex justify-between border-b py-2">
      <span>v{{ version.version_number }} — {{ version.status }} ({{ formatDateTime(version.created_at) }})</span>
      <button
        v-if="version.status === 'superseded'"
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
