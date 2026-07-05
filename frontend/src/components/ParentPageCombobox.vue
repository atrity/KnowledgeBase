<script setup lang="ts">
import { ref, computed } from "vue";

interface PageOption {
  id: number;
  slug: string;
  title: string;
  parent_id?: number | null;
}

const props = defineProps<{ pages: PageOption[]; modelValue: number | null }>();
const emit = defineEmits<{ (e: "update:modelValue", value: number | null): void }>();

const isOpen = ref(false);
const filterText = ref("");

interface FlatOption {
  id: number;
  label: string;
  depth: number;
}

function depthOf(page: PageOption, byId: Map<number, PageOption>): number {
  let depth = 0;
  let current: PageOption | undefined = page;
  const seen = new Set<number>();
  while (current?.parent_id != null && !seen.has(current.id)) {
    seen.add(current.id);
    current = byId.get(current.parent_id);
    depth += 1;
  }
  return depth;
}

const flatOptions = computed<FlatOption[]>(() => {
  const byId = new Map(props.pages.map((p) => [p.id, p]));
  return props.pages
    .map((page) => ({
      id: page.id,
      depth: depthOf(page, byId),
      label: page.title,
    }))
    .sort((a, b) => a.depth - b.depth);
});

const filteredOptions = computed(() => {
  const query = filterText.value.trim().toLowerCase();
  if (!query) return flatOptions.value;
  return flatOptions.value.filter((option) => option.label.toLowerCase().includes(query));
});

function select(id: number | null) {
  emit("update:modelValue", id);
  isOpen.value = false;
  const selected = props.pages.find((p) => p.id === id);
  filterText.value = selected ? selected.title : "";
}

function onFocus() {
  isOpen.value = true;
}
</script>

<template>
  <div class="relative">
    <input
      data-testid="parent-combobox-input"
      v-model="filterText"
      type="text"
      placeholder="Search for a parent page..."
      class="border rounded px-3 py-2 w-full"
      @focus="onFocus"
    />
    <div v-if="isOpen" class="absolute z-10 bg-white border rounded w-full mt-1 max-h-64 overflow-auto">
      <div
        data-testid="parent-combobox-option-none"
        class="px-3 py-2 cursor-pointer hover:bg-gray-100"
        @click="select(null)"
      >
        (No parent — top-level category)
      </div>
      <div
        v-for="option in filteredOptions"
        :key="option.id"
        :data-testid="`parent-combobox-option-${option.id}`"
        class="px-3 py-2 cursor-pointer hover:bg-gray-100"
        @click="select(option.id)"
      >
        {{ "— ".repeat(option.depth) }}{{ option.label }}
      </div>
    </div>
  </div>
</template>
