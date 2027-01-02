<template>
  <DsSheet v-model="open" :title="$t('recipe-explorer.filters')">
    <p v-if="!facets.length" class="filter-sheet__none ds-muted">
      {{ $t("recipe-explorer.nothing-to-filter") }}
    </p>
    <template v-else>
      <div class="filter-sheet__facets" role="group" :aria-label="$t('recipe-explorer.filters')">
        <button
          v-for="facet in facets"
          :key="facet.key"
          type="button"
          class="filter-sheet__facet ds-focus"
          :aria-pressed="facet.key === current?.key"
          @click="currentKey = facet.key"
        >
          {{ facet.label }}
          <span v-if="facet.selected.length" class="filter-sheet__count">{{ facet.selected.length }}</span>
        </button>
      </div>

      <label class="filter-sheet__search">
        <span class="filter-sheet__hidden">{{ searchLabel }}</span>
        <DsIcon name="search" :size="18" />
        <input v-model="search" type="search" autocomplete="off" :placeholder="searchLabel">
      </label>

      <ul v-if="shown.length" class="filter-sheet__options" role="list">
        <li v-for="item in shown" :key="item.id">
          <label class="filter-sheet__option">
            <input
              type="checkbox"
              :checked="isSelected(item.id)"
              @change="toggle(item)"
            >
            {{ item.name }}
          </label>
        </li>
      </ul>
      <p v-else class="filter-sheet__none ds-muted">
        {{ $t("search.no-results") }}
      </p>
      <p v-if="filtered.length > shown.length" class="filter-sheet__more ds-muted">
        {{ $t("recipe-explorer.search-for-more", { count: filtered.length - shown.length }) }}
      </p>

      <label v-if="current && current.requireAll !== undefined && current.selected.length > 1" class="filter-sheet__all">
        <input
          type="checkbox"
          :checked="current.requireAll"
          @change="emit('require-all', current.key, !current.requireAll)"
        >
        {{ $t("recipe-explorer.require-all") }}
      </label>
    </template>

    <div class="filter-sheet__actions">
      <DsButton v-if="facets.some(f => f.selected.length)" variant="line" @click="emit('clear')">
        {{ $t("recipe-explorer.clear") }}
      </DsButton>
      <DsButton variant="dark" class="filter-sheet__done" @click="open = false">
        {{ $t("recipe-explorer.show-recipes") }}
      </DsButton>
    </div>
  </DsSheet>
</template>

<script setup lang="ts">
import type { RecipeFacet, RecipeFacetKey } from "./recipe-facets";
import DsButton from "~/components/Design/DsButton.vue";
import DsIcon from "~/components/Design/DsIcon.vue";
import DsSheet from "~/components/Design/DsSheet.vue";
import { useSearch } from "~/composables/use-search";
import type { ISearchableItem } from "~/composables/use-search";

// A group can hold thousands of foods: the list shows the first ones and the search field finds the rest.
const MAX_SHOWN = 60;

const props = defineProps<{
  facets: RecipeFacet[];
}>();

const emit = defineEmits<{
  "select": [key: RecipeFacetKey, items: ISearchableItem[]];
  "require-all": [key: RecipeFacetKey, value: boolean];
  "clear": [];
}>();

const open = defineModel<boolean>({ default: false });
const i18n = useI18n();

const currentKey = ref<RecipeFacetKey>();
const current = computed(() => props.facets.find(f => f.key === currentKey.value) ?? props.facets[0]);
const searchLabel = computed(() => i18n.t("recipe-explorer.search-in", { name: current.value?.label ?? "" }));

const { search, filtered, reset } = useSearch(computed(() => current.value?.items ?? []));
watch([() => current.value?.key, open], reset);

const shown = computed(() => filtered.value.slice(0, MAX_SHOWN));

function isSelected(id: string) {
  return !!current.value?.selected.some(item => item.id === id);
}

function toggle(item: ISearchableItem) {
  const facet = current.value;
  if (!facet) {
    return;
  }
  if (isSelected(item.id)) {
    emit("select", facet.key, facet.selected.filter(other => other.id !== item.id));
  }
  else {
    emit("select", facet.key, facet.single ? [item] : [...facet.selected, item]);
  }
}
</script>

<style scoped>
.filter-sheet__facets {
  display: flex;
  flex-wrap: wrap;
  gap: var(--ds-space);
  margin: calc(var(--ds-space) * 1.5) 0;
}

.filter-sheet__facet {
  display: inline-flex;
  align-items: center;
  gap: calc(var(--ds-space) * 0.75);
  min-height: 40px;
  padding: 0 calc(var(--ds-space) * 1.75);
  border: 1px solid var(--ds-border);
  border-radius: 20px;
  background: var(--ds-surface);
  color: var(--ds-text);
  font: inherit;
  font-size: var(--ds-t-2);
  font-weight: 600;
  cursor: pointer;
}

.filter-sheet__facet[aria-pressed="true"] {
  border-color: var(--ds-text);
  background: var(--ds-text);
  color: var(--ds-bg);
}

.filter-sheet__count {
  font-weight: 400;
}

.filter-sheet__search {
  display: flex;
  align-items: center;
  gap: var(--ds-space);
  min-height: 44px;
  padding: 0 calc(var(--ds-space) * 1.5);
  border: 1px solid var(--ds-border);
  border-radius: var(--ds-radius-ctl);
  color: var(--ds-text-2);
}

.filter-sheet__search:focus-within {
  border-color: var(--ds-text);
}

.filter-sheet__search input {
  flex: 1;
  min-width: 0;
  border: 0;
  outline: 0;
  background: none;
  color: var(--ds-text);
  font: inherit;
}

.filter-sheet__hidden {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip-path: inset(50%);
}

/* A fixed height, so the sheet does not jump while searching or changing facet. */
.filter-sheet__options {
  height: min(40vh, 320px);
  margin: var(--ds-space) 0 0;
  padding: 0;
  overflow-y: auto;
  list-style: none;
}

.filter-sheet__option,
.filter-sheet__all {
  display: flex;
  align-items: center;
  gap: calc(var(--ds-space) * 1.5);
  min-height: 44px;
  font-size: var(--ds-t-2);
  cursor: pointer;
}

.filter-sheet__options li + li {
  border-top: 1px solid var(--ds-border);
}

.filter-sheet__option input,
.filter-sheet__all input {
  flex: none;
  width: 20px;
  height: 20px;
  accent-color: var(--ds-text);
}

.filter-sheet__all {
  border-top: 1px solid var(--ds-border);
}

.filter-sheet__none {
  margin: calc(var(--ds-space) * 2) 0;
}

.filter-sheet__more {
  margin: var(--ds-space) 0;
  font-size: var(--ds-t-1);
}

.filter-sheet__actions {
  display: flex;
  gap: var(--ds-space);
  margin-top: calc(var(--ds-space) * 1.5);
}

.filter-sheet__done {
  flex: 1;
}
</style>
