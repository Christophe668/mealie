<template>
  <div class="cocktail-list">
    <section v-for="status in (['ready', 'almost'] as const).filter(s => groups[s].length)" :key="status">
      <h2 class="cocktail-list__title">
        {{ $t(`bar.${status}-title`) }}
      </h2>
      <ul class="cocktail-list__rows" role="list">
        <BarCocktailRow v-for="cocktail in groups[status]" :key="cocktail.id" :cocktail="cocktail" />
      </ul>
    </section>

    <BarFold v-if="groups.missing.length" v-model="othersOpen" :title="$t('bar.missing-title')" :count="groups.missing.length">
      <ul class="cocktail-list__rows" role="list">
        <BarCocktailRow v-for="cocktail in groups.missing" :key="cocktail.id" :cocktail="cocktail" />
      </ul>
    </BarFold>

    <p v-if="searching && !groups.ready.length && !groups.almost.length && !groups.missing.length" class="cocktail-list__none ds-muted">
      {{ $t("bar.no-match", { query }) }}
    </p>
  </div>
</template>

<script setup lang="ts">
import BarCocktailRow from "./BarCocktailRow.vue";
import BarFold from "./BarFold.vue";
import { groupCocktails } from "~/lib/bar/cocktails";
import type { BarCocktailOut } from "~/lib/api/types/household";

const props = defineProps<{
  cocktails: BarCocktailOut[];
  query: string;
}>();

const groups = computed(() => groupCocktails(props.cocktails, props.query));
const searching = computed(() => !!props.query.trim());

// Folded until asked for, but open while searching, so a match is never hidden. Ending the search folds it again.
const othersOpen = ref(searching.value);
watch(searching, value => (othersOpen.value = value));
</script>

<style scoped>
.cocktail-list {
  display: flex;
  flex-direction: column;
  gap: calc(var(--ds-space) * 2.5);
}

.cocktail-list__title {
  margin: 0 0 calc(var(--ds-space) * 0.75);
  font-size: var(--ds-t-4);
  font-weight: 700;
  font-variation-settings: "wdth" 92;
  letter-spacing: -0.01em;
}

.cocktail-list__rows {
  margin: 0;
  padding: 0 calc(var(--ds-space) * 1.5);
  border: 1px solid var(--ds-border);
  border-radius: var(--ds-radius-card);
  background: var(--ds-surface);
  list-style: none;
}

.cocktail-list__none {
  margin: 0;
  padding: calc(var(--ds-space) * 3) calc(var(--ds-space) * 2);
  border: 1px dashed var(--ds-border);
  border-radius: var(--ds-radius-card);
  font-size: var(--ds-t-2);
  text-align: center;
}
</style>
