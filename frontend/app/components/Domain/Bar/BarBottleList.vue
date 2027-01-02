<template>
  <div class="bottle-list">
    <label class="bottle-list__search">
      <span class="bottle-list__hidden">{{ $t("bar.search-bottles") }}</span>
      <DsIcon name="search" :size="18" />
      <input v-model="query" type="search" autocomplete="off" enterkeyhint="search" :placeholder="$t('bar.search-bottles')">
    </label>

    <!-- A search looks through the whole bar, so the chips step aside. -->
    <div v-if="!searching && chips.length > 2" class="bottle-list__chips" role="group" :aria-label="$t('bar.bottles')">
      <button
        v-for="chip in chips"
        :key="chip.key"
        type="button"
        class="bottle-list__chip ds-focus"
        :aria-pressed="filter === chip.key"
        @click="filter = chip.key"
      >
        {{ chip.label }}
        <span class="bottle-list__chip-count">{{ chip.count }}</span>
      </button>
    </div>

    <section v-for="group in groups" :key="group.family">
      <h2 class="bottle-list__family">
        {{ labels[group.family] }}
      </h2>
      <ul class="bottle-list__grid" role="list">
        <BarBottleTile v-for="bottle in group.bottles" :key="bottle.id" :bottle="bottle" @open="emit('open', $event)" />
      </ul>
    </section>

    <BarFold v-if="finished.length" v-model="finishedOpen" :title="$t('bar.finished')" :count="finished.length">
      <ul class="bottle-list__grid bottle-list__grid--finished" role="list">
        <BarBottleTile v-for="bottle in finished" :key="bottle.id" :bottle="bottle" @open="emit('open', $event)" />
      </ul>
    </BarFold>

    <p v-if="searching && !groups.length && !finished.length" class="bottle-list__none ds-muted">
      {{ $t("bar.no-bottle-match") }}
    </p>
  </div>
</template>

<script setup lang="ts">
import BarBottleTile from "./BarBottleTile.vue";
import BarFold from "./BarFold.vue";
import DsIcon from "~/components/Design/DsIcon.vue";
import { BOTTLE_FAMILIES, groupBottles, type BottleFamily } from "~/lib/bar/bottles";
import type { BarBottleOut } from "~/lib/api/types/household";

const props = defineProps<{ bottles: BarBottleOut[] }>();
const emit = defineEmits<{ (e: "open", bottle: BarBottleOut): void }>();

const i18n = useI18n();
const labels = computed(() =>
  Object.fromEntries(BOTTLE_FAMILIES.map(family => [family, i18n.t(`bar.family.${family}`)])) as Record<BottleFamily, string>);

const query = ref("");
const searching = computed(() => !!query.value.trim());
const everything = computed(() => groupBottles(props.bottles, "", labels.value));

type Filter = "all" | "low" | BottleFamily;
const filter = ref<Filter>("all");

const chips = computed(() => {
  const open = everything.value.groups.flatMap(group => group.bottles);
  const low = open.filter(bottle => bottle.level === "low").length;
  return [
    { key: "all" as Filter, label: i18n.t("bar.all"), count: open.length },
    ...(low ? [{ key: "low" as Filter, label: i18n.t("bar.running-low"), count: low }] : []),
    ...everything.value.groups.map(group => ({
      key: group.family as Filter, label: labels.value[group.family], count: group.bottles.length,
    })),
  ];
});

// A filter whose chip went away (its last bottle was finished or refilled) falls back to everything.
watch(chips, (list) => {
  if (!list.some(chip => chip.key === filter.value)) {
    filter.value = "all";
  }
});

const shown = computed(() => (searching.value ? groupBottles(props.bottles, query.value, labels.value) : everything.value));

const groups = computed(() => {
  if (searching.value || filter.value === "all") {
    return shown.value.groups;
  }
  if (filter.value === "low") {
    return shown.value.groups
      .map(group => ({ ...group, bottles: group.bottles.filter(bottle => bottle.level === "low") }))
      .filter(group => group.bottles.length);
  }
  return shown.value.groups.filter(group => group.family === filter.value);
});
const finished = computed(() => (searching.value || filter.value === "all" ? shown.value.finished : []));

// Folded until asked for, but open while searching, so a match is never hidden.
const finishedOpen = ref(false);
watch(searching, value => (finishedOpen.value = value));
</script>

<style scoped>
.bottle-list {
  display: flex;
  flex-direction: column;
  gap: calc(var(--ds-space) * 2);
}

.bottle-list__hidden {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip-path: inset(50%);
  white-space: nowrap;
}

.bottle-list__search {
  display: flex;
  align-items: center;
  gap: var(--ds-space);
  min-height: 46px;
  padding: 0 calc(var(--ds-space) * 1.5);
  border: 1px solid var(--ds-border);
  border-radius: var(--ds-radius-card);
  background: var(--ds-surface);
  color: var(--ds-text-2);
}

.bottle-list__search:focus-within {
  border-color: var(--ds-text);
  outline: 2px solid var(--ds-text);
  outline-offset: 2px;
}

.bottle-list__search input {
  flex: 1;
  min-width: 0;
  min-height: 44px;
  padding: 0;
  border: 0;
  outline: none;
  background: transparent;
  color: var(--ds-text);
  font: inherit;
  font-size: var(--ds-t-3);
}

.bottle-list__search input::placeholder {
  color: var(--ds-text-2);
  opacity: 1;
}

/* Phone: one sideways-scrolling row of chips, edge to edge. */
.bottle-list__chips {
  display: flex;
  gap: calc(var(--ds-space) * 0.75);
  margin: 0 calc(var(--ds-space) * -2);
  padding: 2px calc(var(--ds-space) * 2);
  overflow-x: auto;
  scrollbar-width: none;
}

.bottle-list__chip {
  display: inline-flex;
  flex: none;
  align-items: center;
  gap: calc(var(--ds-space) * 0.75);
  min-height: 40px;
  padding: 0 calc(var(--ds-space) * 1.5);
  border: 1px solid var(--ds-border);
  border-radius: 999px;
  background: var(--ds-surface);
  color: var(--ds-text);
  font: inherit;
  font-size: var(--ds-t-2);
  font-weight: 550;
  cursor: pointer;
}

.bottle-list__chip[aria-pressed="true"] {
  border-color: var(--ds-text);
  background: var(--ds-text);
  color: var(--ds-surface);
}

.bottle-list__chip-count {
  opacity: 0.7;
  font-variant-numeric: tabular-nums;
  font-weight: 500;
}

.bottle-list__family {
  margin: 0 0 var(--ds-space);
  font-size: var(--ds-t-4);
  font-weight: 700;
  font-variation-settings: "wdth" 92;
  letter-spacing: -0.01em;
}

.bottle-list__grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: calc(var(--ds-space) * 2) calc(var(--ds-space) * 1.25);
  margin: 0;
  padding: 0;
  list-style: none;
}

.bottle-list__grid--finished {
  opacity: 0.7;
}

.bottle-list__none {
  margin: 0;
  padding: calc(var(--ds-space) * 3) calc(var(--ds-space) * 2);
  border: 1px dashed var(--ds-border);
  border-radius: var(--ds-radius-card);
  font-size: var(--ds-t-2);
  text-align: center;
}

@media (min-width: 600px) {
  .bottle-list__grid {
    grid-template-columns: repeat(auto-fill, minmax(132px, 1fr));
  }
}

@media (min-width: 1024px) {
  .bottle-list__chips {
    flex-wrap: wrap;
    margin: 0;
    padding: 0;
    overflow: visible;
  }
}
</style>
