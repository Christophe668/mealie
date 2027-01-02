<template>
  <div v-if="!redirecting" class="home">
    <p v-if="loadFailed && !loading" class="home__error" role="status">
      {{ $t("home-today.load-failed") }}
      <button type="button" class="home__retry ds-focus" @click="refresh()">
        {{ $t("home-today.try-again") }}
      </button>
    </p>

    <div class="home__top">
      <HomeTonightBoard
        :entry="tonight"
        :loading="loading"
        :group-slug="groupSlug"
        :last-made="tonightLastMade"
        :has-connection="hasConnection"
        :planner-to="plannerTo"
        :today="today"
        @swap="swapOpen = true"
      />
      <HomeSideCards
        :lunch="lunch"
        :open-list="openList"
        :loading="loading"
        :group-slug="groupSlug"
        :planner-to="plannerTo"
      />
    </div>

    <ul v-if="!loading && toReview.length" class="home__review">
      <li v-for="entry in toReview" :key="entry.id">
        <NuxtLink :to="howWasItTo(groupSlug, entry, today)" class="home__review-link ds-focus">
          <DsIcon name="silverwareForkKnife" :size="18" />
          <span>{{ $t("home-today.how-was-yesterdays", { name: entry.recipe?.name || entry.title }) }}</span>
          <DsIcon name="chevronRight" :size="18" class="home__review-chevron" />
        </NuxtLink>
      </li>
    </ul>

    <HomeWeekStrip
      :days="week"
      :today="today"
      :group-slug="groupSlug"
      :planner-path="PLANNER_PATH"
      :loading="loading"
      @move="moveEntry"
    />

    <!-- The phone's tab bar has no room for Bar; on desktop it is in the rail. -->
    <NuxtLink to="/household/bar" class="home__review-link home__bar-link ds-focus ds-mobile-only">
      <DsIcon name="glassCocktail" :size="18" />
      <span>{{ $t("app-shell.bar") }}</span>
      <DsIcon name="chevronRight" :size="18" class="home__review-chevron" />
    </NuxtLink>

    <HomeRecipeShelf
      :title="$t('home-today.make-again')"
      :recipes="makeAgain"
      :loading="loading"
      :group-slug="groupSlug"
      :fact="makeAgainFact"
      :empty-text="$t('home-today.make-again-empty')"
    />

    <HomeRecipeShelf
      :title="$t('home-today.recently-added')"
      :recipes="recent"
      :loading="loading"
      :group-slug="groupSlug"
      :fact="duration"
      :action="{ label: $t('home-today.see-all'), to: recipesPath }"
      :empty-text="$t('home-today.recently-added-empty')"
      :empty-action="{ label: $t('home-today.add-a-recipe'), to: `/g/${groupSlug}/r/create/url` }"
    />

    <GroupMealPlanEntryDialog
      v-model="swapOpen"
      :entry="tonight"
      :date="today"
      @create="saveEntry"
      @update="saveEntry"
    />
  </div>
</template>

<script setup lang="ts">
import { format } from "date-fns";
import HomeRecipeShelf from "~/components/Domain/Home/HomeRecipeShelf.vue";
import HomeSideCards from "~/components/Domain/Home/HomeSideCards.vue";
import HomeTonightBoard from "~/components/Domain/Home/HomeTonightBoard.vue";
import HomeWeekStrip from "~/components/Domain/Home/HomeWeekStrip.vue";
import GroupMealPlanEntryDialog from "~/components/Domain/Household/GroupMealPlanEntryDialog.vue";
import DsIcon from "~/components/Design/DsIcon.vue";
import { useAppShellTitle } from "~/composables/use-app-shell-title";
import { useLoggedInState } from "~/composables/use-logged-in-state";
import { howWasItTo, useToday, useTodayFormat } from "~/composables/use-today";
import type { RecipeSummary } from "~/lib/api/types/recipe";

const PLANNER_PATH = "/household/mealplan/planner/view";
/** Query keys the recipe explorer understands; old links put them on the group index. */
const EXPLORER_QUERY_KEYS = [
  "search", "auto", "orderBy", "orderDirection",
  "categories", "tags", "tools", "foods", "households",
  "requireAllCategories", "requireAllTags", "requireAllTools", "requireAllFoods",
];

const route = useRoute();
const i18n = useI18n();
const { isOwnGroup } = useLoggedInState();

const groupSlug = computed(() => route.params.groupSlug as string);
const recipesPath = computed(() => `/g/${groupSlug.value}/recipes`);

// Home is the signed-in household's day. Visitors of a public group, and explorer links aimed at the
// old group index, go to the recipe explorer instead.
const redirecting = !isOwnGroup.value || Object.keys(route.query).some(key => EXPLORER_QUERY_KEYS.includes(key));
if (redirecting) {
  navigateTo({ path: recipesPath.value, query: route.query }, { replace: true });
}

const {
  today,
  tonight,
  tonightLastMade,
  toReview,
  lunch,
  week,
  openList,
  makeAgain,
  recent,
  lastMade,
  hasConnection,
  loading,
  loadFailed,
  refresh,
  saveEntry,
  moveEntry,
} = useToday();
const { duration, lastMadeLabel } = useTodayFormat();

// The planner opens on the week that holds today.
const plannerTo = computed(() => `${PLANNER_PATH}?start=${format(today.value, "yyyy-MM-dd")}`);

function makeAgainFact(recipe: RecipeSummary) {
  return recipe.slug ? lastMadeLabel(lastMade.value[recipe.slug], today.value) : "";
}

const swapOpen = ref(false);

const dateTitle = computed(() =>
  // "Saturday 24 October" rather than the locale's comma-joined form.
  today.value
    .toLocaleDateString(i18n.locale.value, { weekday: "long", day: "numeric", month: "long" })
    .replace(/,/g, ""),
);
useAppShellTitle(dateTitle);
useSeoMeta({ title: () => i18n.t("app-shell.today") });

onMounted(() => {
  if (!redirecting) {
    refresh();
  }
});
</script>

<style scoped>
.home__top {
  display: grid;
  grid-template-columns: minmax(0, 7fr) minmax(0, 5fr);
  gap: calc(var(--ds-space) * 3);
  align-items: stretch;
}

.home__review {
  display: flex;
  flex-direction: column;
  gap: var(--ds-space);
  margin: calc(var(--ds-space) * 3) 0 0;
  padding: 0;
  list-style: none;
}

.home__review-link {
  display: flex;
  align-items: center;
  gap: calc(var(--ds-space) * 1.5);
  min-height: 48px;
  padding: var(--ds-space) calc(var(--ds-space) * 2);
  border: 1px solid var(--ds-border);
  border-radius: var(--ds-radius-card);
  background: var(--ds-surface);
  color: var(--ds-text);
  font-size: var(--ds-t-3);
  font-weight: 600;
  text-decoration: none;
}

.home__review-link:hover {
  border-color: var(--ds-text-2);
}

.home__bar-link {
  margin-top: calc(var(--ds-space) * 2);
}

.home__review-chevron {
  margin-left: auto;
  color: var(--ds-text-2);
}

.home__error {
  margin: 0 0 calc(var(--ds-space) * 2);
  color: var(--ds-text-2);
  font-size: var(--ds-t-2);
}

.home__retry {
  padding: 0;
  border: 0;
  background: none;
  color: var(--ds-text);
  font: inherit;
  font-weight: 600;
  text-decoration: underline;
  text-underline-offset: 3px;
  cursor: pointer;
}

@media (max-width: 1023px) {
  .home__top {
    grid-template-columns: minmax(0, 1fr);
    gap: calc(var(--ds-space) * 2);
  }
}
</style>
