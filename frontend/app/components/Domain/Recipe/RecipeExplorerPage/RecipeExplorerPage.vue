<template>
  <div class="explorer">
    <form role="search" class="explorer__bar" @submit.prevent="onSubmit">
      <label class="explorer__search">
        <span class="explorer__hidden">{{ $t("app-shell.search-recipes") }}</span>
        <DsIcon name="search" :size="18" />
        <input
          ref="input"
          v-model="state.search"
          type="search"
          autocomplete="off"
          enterkeyhint="search"
          aria-keyshortcuts="Meta+K Control+K"
          :placeholder="$t('app-shell.search-recipes')"
        >
      </label>
      <DsButton variant="line" icon="filter" class="explorer__filter" @click="filtersOpen = true">
        {{ $t("recipe-explorer.filter") }}
        <span v-if="active.length" class="explorer__count">{{ active.length }}</span>
      </DsButton>
    </form>

    <div class="explorer__tools">
      <AppShellMenu
        :items="sortItems"
        :label="$t('general.sort')"
        :trigger-label="$t('recipe-explorer.sorted-by', { name: sortName })"
        trigger-class="explorer__tool ds-focus"
        placement="bottom-start"
      >
        <template #trigger>
          <DsIcon :name="state.orderDirection === 'asc' ? 'sortAscending' : 'sortDescending'" :size="18" />
          {{ sortName }}
        </template>
      </AppShellMenu>
      <button
        type="button"
        class="explorer__tool explorer__random ds-focus"
        :aria-label="$t('recipe-explorer.surprise')"
        :title="$t('recipe-explorer.surprise')"
        @click="list?.navigateRandom()"
      >
        <DsIcon name="diceMultiple" :size="20" />
      </button>
      <AppShellMenu
        :items="links"
        :label="$t('recipes-links.label')"
        :trigger-label="$t('recipes-links.label')"
        trigger-class="explorer__tool ds-focus"
      >
        <template #trigger>
          <DsIcon name="dotsVertical" :size="20" />
        </template>
      </AppShellMenu>
    </div>

    <div v-if="active.length" class="explorer__active">
      <button
        v-for="{ facet, item } in active"
        :key="`${facet.key}-${item.id}`"
        type="button"
        class="explorer__chip ds-focus"
        :aria-label="$t('recipe-explorer.remove-filter', { name: item.name })"
        @click="select(facet.key, facet.selected.filter(other => other.id !== item.id))"
      >
        {{ item.name }}
        <DsIcon name="close" :size="16" />
      </button>
      <button type="button" class="explorer__clear ds-focus" @click="clearFilters">
        {{ $t("recipe-explorer.clear") }}
      </button>
    </div>

    <RecipeCardSection
      v-if="ready"
      ref="list"
      disable-toolbar
      disable-sort
      :recipes="recipes"
      :query="passedQueryWithSeed"
      @replace-recipes="replaceRecipes"
      @append-recipes="appendRecipes"
    >
      <template #cards>
        <ul v-if="recipes.length" class="explorer__grid" role="list">
          <RecipeTile
            v-for="recipe in recipes"
            :key="recipe.id!"
            :recipe="recipe"
            :group-slug="groupSlug"
            :order-by="state.orderBy"
          />
        </ul>
        <DsEmpty
          v-else-if="state.search || active.length"
          :title="$t('search.no-results')"
          :action="{ label: $t('recipe-explorer.clear-all'), onClick: clearAll }"
        />
        <DsEmpty
          v-else
          :title="$t('recipe-explorer.empty')"
          :action="isOwnGroup ? { label: $t('recipe-explorer.add-first'), to: `/g/${groupSlug}/r/create/url` } : undefined"
        />
      </template>
    </RecipeCardSection>

    <RecipeFilterSheet
      v-model="filtersOpen"
      :facets="facets"
      @select="select"
      @require-all="setRequireAll"
      @clear="clearFilters"
    />
  </div>
</template>

<script setup lang="ts">
import { useEventListener } from "@vueuse/core";
import RecipeFilterSheet from "./RecipeFilterSheet.vue";
import RecipeTile from "./RecipeTile.vue";
import type { RecipeFacet, RecipeFacetKey } from "./recipe-facets";
import DsButton from "~/components/Design/DsButton.vue";
import DsEmpty from "~/components/Design/DsEmpty.vue";
import DsIcon from "~/components/Design/DsIcon.vue";
import RecipeCardSection from "~/components/Domain/Recipe/RecipeCardSection.vue";
import AppShellMenu from "~/components/Layout/AppShellMenu.vue";
import { useLazyRecipes } from "~/composables/recipes";
import {
  useCategoryStore,
  useFoodStore,
  useHouseholdStore,
  usePublicCategoryStore,
  usePublicFoodStore,
  usePublicHouseholdStore,
  usePublicTagStore,
  usePublicToolStore,
  useTagStore,
  useToolStore,
} from "~/composables/store";
import { useLoggedInState } from "~/composables/use-logged-in-state";
import { clearRecipeExplorerSearchState, useRecipeExplorerSearch } from "~/composables/use-recipe-explorer-search";
import type { ISearchableItem } from "~/composables/use-search";
import type { Icon } from "~/lib/icons/icon-type";
import type { AppShellMenuItem } from "~/types/application-types";

defineProps<{
  /** The other ways into the recipes: cookbooks, organizers, favourites, timeline and the finder. */
  links: AppShellMenuItem[];
}>();

const auth = useMealieAuth();
const route = useRoute();
const i18n = useI18n();
const { isOwnGroup } = useLoggedInState();
const groupSlug = computed(() => route.params.groupSlug as string || auth.user.value?.groupSlug || "");

const {
  state,
  selectedCategories,
  selectedFoods,
  selectedHouseholds,
  selectedTags,
  selectedTools,
  passedQueryWithSeed,
  search,
  reset,
  toggleOrderDirection,
  setOrderBy,
  setRandomOrderBy,
  initialize,
} = useRecipeExplorerSearch(groupSlug);

const { recipes, appendRecipes, replaceRecipes } = useLazyRecipes(isOwnGroup.value ? null : groupSlug.value);

const own = isOwnGroup.value;
const { store: categories } = own ? useCategoryStore() : usePublicCategoryStore(groupSlug.value);
const { store: tags } = own ? useTagStore() : usePublicTagStore(groupSlug.value);
const { store: tools } = own ? useToolStore() : usePublicToolStore(groupSlug.value);
const { store: foods } = own ? useFoodStore() : usePublicFoodStore(groupSlug.value);
const { store: households } = own ? useHouseholdStore() : usePublicHouseholdStore(groupSlug.value);

const list = useTemplateRef<InstanceType<typeof RecipeCardSection>>("list");
const input = useTemplateRef<HTMLInputElement>("input");
const ready = ref(false);
const filtersOpen = ref(false);

onMounted(async () => {
  await initialize();
  // The page always searches as you type; an old link or session may still say otherwise.
  state.value.auto = true;
  ready.value = true;
});
// A fresh state on the next visit; the last search itself is kept in the session.
onUnmounted(() => clearRecipeExplorerSearchState(groupSlug.value));

function onSubmit() {
  search();
  // Closes the phone's keyboard, which hides the results.
  input.value?.blur();
}

/* Filters */
const selections = {
  categories: selectedCategories,
  tags: selectedTags,
  tools: selectedTools,
  foods: selectedFoods,
  households: selectedHouseholds,
} as Record<RecipeFacetKey, Ref<ISearchableItem[]>>;

const requireAllKeys = {
  categories: "requireAllCategories",
  tags: "requireAllTags",
  tools: "requireAllTools",
  foods: "requireAllFoods",
} as const;

const facets = computed<RecipeFacet[]>(() => {
  const all: [RecipeFacetKey, string, unknown[] | null | undefined][] = [
    ["categories", i18n.t("recipes-links.categories"), categories.value],
    ["tags", i18n.t("recipes-links.tags"), tags.value],
    ["foods", i18n.t("recipe-explorer.ingredients"), foods.value],
    ["tools", i18n.t("recipes-links.tools"), tools.value],
    // With a single household there is nothing to choose.
    ["households", i18n.t("household.households"), (households.value?.length ?? 0) > 1 ? households.value : []],
  ];
  return all
    .filter(([key, , items]) => items?.length || selections[key].value.length)
    .map(([key, label, items]) => ({
      key,
      label,
      items: (items ?? []) as ISearchableItem[],
      selected: selections[key].value,
      single: key === "households",
      requireAll: key === "households" ? undefined : state.value[requireAllKeys[key]],
    }));
});

const active = computed(() => facets.value.flatMap(facet => facet.selected.map(item => ({ facet, item }))));

function select(key: RecipeFacetKey, items: ISearchableItem[]) {
  selections[key].value = items;
}

function setRequireAll(key: RecipeFacetKey, value: boolean) {
  if (key !== "households") {
    state.value[requireAllKeys[key]] = value;
  }
}

/** Filters only: the search text and the sort stay. */
function clearFilters() {
  for (const key of Object.keys(selections) as RecipeFacetKey[]) {
    selections[key].value = [];
    setRequireAll(key, false);
  }
}

function clearAll() {
  const { orderBy, orderDirection } = state.value;
  reset();
  setOrderBy(orderBy, orderDirection);
}

/* Sort */
const sorts = computed(() => {
  const all: { value: string; label: string; icon: keyof Icon; direction: "asc" | "desc" }[] = [
    { value: "created_at", label: i18n.t("recipe-explorer.sort-newest"), icon: "newBox", direction: "desc" },
    { value: "name", label: i18n.t("recipe-explorer.sort-name"), icon: "orderAlphabeticalAscending", direction: "asc" },
    { value: "last_made", label: i18n.t("recipe-explorer.sort-last-made"), icon: "chefHat", direction: "desc" },
    { value: "rating", label: i18n.t("general.rating"), icon: "star", direction: "desc" },
    { value: "total_time_seconds", label: i18n.t("recipe.total-time"), icon: "clockOutline", direction: "asc" },
    { value: "updated_at", label: i18n.t("recipe-explorer.sort-updated"), icon: "update", direction: "desc" },
    { value: "random", label: i18n.t("general.random"), icon: "diceMultiple", direction: "desc" },
  ];
  return all.filter(sort => isOwnGroup.value || sort.value !== "last_made");
});

const sortName = computed(() => (sorts.value.find(sort => sort.value === state.value.orderBy) ?? sorts.value[0]!).label);

const sortItems = computed<AppShellMenuItem[]>(() => [
  ...sorts.value.map(sort => ({
    key: sort.value,
    label: sort.label,
    icon: sort.icon,
    checked: sort.value === state.value.orderBy,
    onSelect: () => sortBy(sort.value, sort.direction),
  })),
  ...(state.value.orderBy === "random"
    ? []
    : [{
        key: "reverse",
        label: i18n.t("recipe-explorer.reverse"),
        icon: "sortAscending" as const,
        dividerBefore: true,
        onSelect: toggleOrderDirection,
      }]),
]);

function sortBy(value: string, direction: "asc" | "desc") {
  if (value === "random") {
    // Choosing it again shuffles again.
    setRandomOrderBy();
  }
  else if (value !== state.value.orderBy) {
    // Each sort starts the way one expects: A to Z, quickest first, newest first.
    setOrderBy(value, direction);
  }
}

// The shell's search field steps aside on this page, so its shortcut comes here.
useEventListener(window, "keydown", (event: KeyboardEvent) => {
  const target = event.target;
  const typing = target instanceof HTMLElement && target !== input.value
    && (target.isContentEditable || ["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName));
  if (event.key.toLowerCase() === "k" && (event.metaKey || event.ctrlKey) && !typing) {
    event.preventDefault();
    input.value?.focus();
    input.value?.select();
  }
});
</script>

<style scoped>
.explorer__bar {
  display: flex;
  gap: var(--ds-space);
}

.explorer__search {
  display: flex;
  flex: 1;
  align-items: center;
  gap: var(--ds-space);
  min-width: 0;
  min-height: 44px;
  padding: 0 calc(var(--ds-space) * 1.5);
  border: 1px solid var(--ds-border);
  border-radius: var(--ds-radius-ctl);
  background: var(--ds-surface);
  color: var(--ds-text-2);
}

.explorer__search:focus-within {
  border-color: var(--ds-text);
}

.explorer__search input {
  flex: 1;
  min-width: 0;
  border: 0;
  outline: 0;
  background: none;
  color: var(--ds-text);
  font: inherit;
}

.explorer__search input::placeholder {
  color: var(--ds-text-2);
  opacity: 1;
}

.explorer__hidden {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip-path: inset(50%);
}

.explorer__filter {
  min-height: 44px;
}

.explorer__count {
  min-width: 20px;
  padding: 1px 5px;
  border-radius: 10px;
  background: var(--ds-text);
  color: var(--ds-bg);
  font-size: var(--ds-t-1);
  text-align: center;
}

.explorer__tools {
  position: relative;
  /* Its menus open over the recipes. */
  z-index: 2;
  display: flex;
  align-items: center;
  margin: calc(var(--ds-space) * 0.5) 0 var(--ds-space);
}

.explorer__tools :deep(.explorer__tool) {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: var(--ds-space);
  min-width: 44px;
  min-height: 44px;
  padding: 0 var(--ds-space);
  border: 0;
  border-radius: var(--ds-radius-ctl);
  background: none;
  color: var(--ds-text);
  font: inherit;
  font-size: var(--ds-t-2);
  font-weight: 600;
  cursor: pointer;
}

.explorer__random {
  margin-left: auto;
}

.explorer__active {
  display: flex;
  flex-wrap: wrap;
  gap: var(--ds-space);
  margin-bottom: calc(var(--ds-space) * 2);
}

.explorer__chip,
.explorer__clear {
  display: inline-flex;
  align-items: center;
  gap: calc(var(--ds-space) * 0.75);
  min-height: 40px;
  padding: 0 calc(var(--ds-space) * 1.5);
  border: 1px solid var(--ds-border);
  border-radius: 20px;
  background: var(--ds-surface);
  color: var(--ds-text);
  font: inherit;
  font-size: var(--ds-t-2);
  cursor: pointer;
}

.explorer__clear {
  border-color: transparent;
  background: none;
  font-weight: 600;
}

.explorer__grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(210px, 1fr));
  gap: calc(var(--ds-space) * 3) calc(var(--ds-space) * 2.5);
  margin: 0;
  padding: 0;
  list-style: none;
}

@media (max-width: 599px) {
  .explorer__grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: calc(var(--ds-space) * 2) calc(var(--ds-space) * 1.5);
  }
}
</style>
