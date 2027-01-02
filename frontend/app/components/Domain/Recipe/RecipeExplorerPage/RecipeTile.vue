<template>
  <li class="recipe-tile">
    <NuxtLink :to="`/g/${groupSlug}/r/${recipe.slug}`" class="recipe-tile__link ds-focus">
      <span class="recipe-tile__media">
        <img
          v-if="recipe.id && recipe.image && !failed"
          :src="recipeSmallImage(recipe.id, recipe.image)"
          alt=""
          loading="lazy"
          @error="failed = true"
        >
        <DsIcon v-else name="silverwareForkKnife" :size="28" class="recipe-tile__placeholder" />
      </span>
      <span class="recipe-tile__name">{{ recipe.name }}</span>
      <span v-if="fact" class="recipe-tile__fact ds-muted">{{ fact }}</span>
    </NuxtLink>
    <template v-if="isOwnGroup && recipe.id && recipe.slug">
      <!-- Shows on favourites only: a heart on every photo would be noise. -->
      <span class="recipe-tile__heart">
        <RecipeFavoriteBadge :recipe-id="recipe.id" />
      </span>
      <RecipeContextMenu
        class="recipe-tile__menu"
        :slug="recipe.slug"
        :name="recipe.name || ''"
        :recipe-id="recipe.id"
        :menu-top="false"
        :use-items="{
          delete: false,
          edit: false,
          download: true,
          mealplanner: true,
          shoppingList: true,
          print: false,
          printPreferences: false,
          share: true,
        }"
      />
    </template>
  </li>
</template>

<script setup lang="ts">
import DsIcon from "~/components/Design/DsIcon.vue";
import RecipeContextMenu from "~/components/Domain/Recipe/RecipeContextMenu/RecipeContextMenu.vue";
import RecipeFavoriteBadge from "~/components/Domain/Recipe/RecipeFavoriteBadge.vue";
import { useStaticRoutes } from "~/composables/api";
import { useLoggedInState } from "~/composables/use-logged-in-state";
import type { Recipe } from "~/lib/api/types/recipe";

const props = defineProps<{
  recipe: Recipe;
  groupSlug: string;
  /** The list's sort: the tile's one fact is what the list is sorted by, or the total time. */
  orderBy?: string;
}>();

const i18n = useI18n();
const { recipeSmallImage } = useStaticRoutes();
const { isOwnGroup } = useLoggedInState();

const failed = ref(false);
watch(() => props.recipe.image, () => (failed.value = false));

const fact = computed(() => {
  const { rating, lastMade, totalTime } = props.recipe;
  if (props.orderBy === "rating") {
    return rating ? `★ ${i18n.n(rating, { maximumFractionDigits: 1 })}` : "";
  }
  if (props.orderBy === "last_made") {
    return lastMade
      ? i18n.t("recipe-explorer.made-on", { date: i18n.d(new Date(lastMade), { day: "numeric", month: "short", year: "numeric" }) })
      : i18n.t("recipe-explorer.never-made");
  }
  return totalTime || "";
});
</script>

<style scoped>
.recipe-tile {
  position: relative;
  min-width: 0;
}

.recipe-tile__link {
  display: flex;
  flex-direction: column;
  height: 100%;
  border-radius: var(--ds-radius-card);
  color: var(--ds-text);
  text-decoration: none;
}

.recipe-tile__media {
  position: relative;
  display: grid;
  aspect-ratio: 4 / 3;
  margin-bottom: var(--ds-space);
  overflow: hidden;
  place-items: center;
  border: 1px solid var(--ds-border);
  border-radius: var(--ds-radius-card);
  background: var(--ds-surface);
  color: var(--ds-text-2);
}

.recipe-tile__media img {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.recipe-tile__placeholder {
  opacity: 0.6;
}

/* The menu button sits at the end of the text, outside the link. */
.recipe-tile__name,
.recipe-tile__fact {
  padding-right: calc(var(--ds-space) * 4.5);
}

.recipe-tile__name {
  display: -webkit-box;
  overflow: hidden;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
  line-clamp: 2;
  font-size: var(--ds-t-2);
  font-weight: 600;
  line-height: 1.25;
  overflow-wrap: anywhere;
}

/* Two narrow columns on phones: a third line reads most names in full. */
@media (max-width: 599px) {
  .recipe-tile__name {
    -webkit-line-clamp: 3;
    line-clamp: 3;
  }
}

.recipe-tile__link:hover .recipe-tile__name {
  text-decoration: underline;
}

.recipe-tile__fact {
  margin-top: calc(var(--ds-space) * 0.25);
  font-size: var(--ds-t-1);
}

.recipe-tile__heart {
  position: absolute;
  top: var(--ds-space);
  right: var(--ds-space);
}

/* Upstream's button is a filled Vuetify square; here it is a quiet disc on the photo. */
.recipe-tile__heart :deep(.v-btn) {
  width: 36px;
  height: 36px;
  border-radius: 50%;
  background: var(--ds-surface) !important;
}

.recipe-tile__heart :deep(.v-icon) {
  color: var(--ds-text) !important;
}

/* Height of the photo (4:3 of the tile's width), then the gap under it. */
.recipe-tile {
  container-type: inline-size;
}

.recipe-tile__menu {
  position: absolute;
  top: 75cqw;
  right: calc(var(--ds-space) * -0.75);
}

.recipe-tile__menu :deep(.v-btn) {
  width: 40px;
  height: 40px;
  background: none;
}
</style>
