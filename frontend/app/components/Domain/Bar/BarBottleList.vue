<template>
  <div class="bottle-list">
    <section v-for="group in sorted.groups" :key="group.kind" class="bottle-list__group">
      <h2 class="bottle-list__kind">
        {{ group.kind }}
      </h2>
      <ul class="bottle-list__rows" role="list">
        <BarBottleRow v-for="bottle in group.bottles" :key="bottle.id" :bottle="bottle" :today="today" v-on="forward" />
      </ul>
    </section>

    <BarFold v-if="sorted.finished.length" :title="$t('bar.finished')" :count="sorted.finished.length">
      <ul class="bottle-list__rows" role="list">
        <BarBottleRow v-for="bottle in sorted.finished" :key="bottle.id" :bottle="bottle" :today="today" v-on="forward" />
      </ul>
    </BarFold>
  </div>
</template>

<script setup lang="ts">
import BarBottleRow from "./BarBottleRow.vue";
import BarFold from "./BarFold.vue";
import { groupBottles } from "~/lib/bar/bottles";
import type { BarBottleOut, BottleLevel } from "~/lib/api/types/household";

const props = defineProps<{
  bottles: BarBottleOut[];
  today: Date;
}>();

const emit = defineEmits<{
  (e: "edit" | "opened" | "remove", bottle: BarBottleOut): void;
  (e: "level", bottle: BarBottleOut, level: BottleLevel): void;
}>();

const sorted = computed(() => groupBottles(props.bottles));

const forward = {
  edit: (bottle: BarBottleOut) => emit("edit", bottle),
  opened: (bottle: BarBottleOut) => emit("opened", bottle),
  remove: (bottle: BarBottleOut) => emit("remove", bottle),
  level: (bottle: BarBottleOut, level: BottleLevel) => emit("level", bottle, level),
};
</script>

<style scoped>
.bottle-list {
  display: flex;
  flex-direction: column;
  gap: calc(var(--ds-space) * 2.5);
}

.bottle-list__kind {
  margin: 0 0 calc(var(--ds-space) * 0.75);
  font-size: var(--ds-t-4);
  font-weight: 700;
  font-variation-settings: "wdth" 92;
  letter-spacing: -0.01em;
  overflow-wrap: anywhere;
}

/* "gin" reads as a heading; the rest of the name keeps its case ("St-Germain"). */
.bottle-list__kind::first-letter {
  text-transform: uppercase;
}

.bottle-list__rows {
  margin: 0;
  padding: 0 calc(var(--ds-space) * 1.5);
  border: 1px solid var(--ds-border);
  border-radius: var(--ds-radius-card);
  background: var(--ds-surface);
  list-style: none;
}
</style>
