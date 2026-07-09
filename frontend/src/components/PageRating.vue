<script setup lang="ts">
import { ref } from "vue";
import { usePagesStore } from "../stores/pages";

const props = defineProps<{ slug: string }>();
const pagesStore = usePagesStore();
const submittedRating = ref<number | null>(null);

async function rate(score: number) {
  await pagesStore.submitRating(props.slug, score);
  submittedRating.value = score;
}
</script>

<template>
  <section class="mt-12 pt-8 border-t text-center">
    <p class="text-sm font-semibold text-gray-500 uppercase tracking-wide mb-4">Did this answer your question?</p>
    <div class="flex justify-center gap-2">
      <button
        v-for="n in 5"
        :key="n"
        type="button"
        :data-testid="`rating-star-${n}`"
        class="text-2xl"
        :class="submittedRating !== null && n <= submittedRating ? 'text-yellow-400' : 'text-gray-300'"
        @click="rate(n)"
      >
        ★
      </button>
    </div>
    <p v-if="submittedRating !== null" data-testid="rating-thanks" class="mt-2 text-sm text-gray-500">
      Thanks for your feedback!
    </p>
  </section>
</template>
