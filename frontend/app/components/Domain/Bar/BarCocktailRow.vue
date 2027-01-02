<template>
  <li class="cocktail-row">
    <NuxtLink :to="`/household/bar/${cocktail.id}`" class="cocktail-row__link ds-focus">
      <img
        v-if="cocktail.image"
        :src="cocktailSmallImage(cocktail.id, cocktail.image)"
        alt=""
        loading="lazy"
        class="cocktail-row__photo"
      >
      <span v-else class="cocktail-row__photo cocktail-row__photo--none">
        <DsIcon name="glassCocktail" :size="24" />
      </span>
      <span class="cocktail-row__text">
        <span class="cocktail-row__name">{{ cocktail.name }}</span>
        <span v-if="detail" class="cocktail-row__detail">{{ detail }}</span>
      </span>
    </NuxtLink>
  </li>
</template>

<script setup lang="ts">
import DsIcon from "~/components/Design/DsIcon.vue";
import { useStaticRoutes } from "~/composables/api";
import type { BarCocktailOut } from "~/lib/api/types/household";

const props = defineProps<{ cocktail: BarCocktailOut }>();

const i18n = useI18n();
const { cocktailSmallImage } = useStaticRoutes();

/** What is in it when it can be made, else what is missing. Garnishes are left out of both. */
const detail = computed(() => {
  if (props.cocktail.missing.length) {
    return i18n.t("bar.needs", { names: props.cocktail.missing.join(", ") });
  }
  return props.cocktail.ingredients.filter(ingredient => !ingredient.optional).map(ingredient => ingredient.name).join(", ");
});
</script>

<style scoped>
.cocktail-row {
  border-bottom: 1px solid var(--ds-border);
}

.cocktail-row:last-child {
  border-bottom: 0;
}

.cocktail-row__link {
  display: flex;
  align-items: center;
  gap: calc(var(--ds-space) * 1.5);
  min-height: 72px;
  padding: var(--ds-space) 0;
  border-radius: var(--ds-radius-ctl);
  color: var(--ds-text);
  text-decoration: none;
}

.cocktail-row__photo {
  flex: none;
  width: 56px;
  height: 56px;
  border-radius: var(--ds-radius-ctl);
  object-fit: cover;
}

.cocktail-row__photo--none {
  display: grid;
  place-items: center;
  background: var(--ds-bg);
  color: var(--ds-text-2);
}

.cocktail-row__text {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.cocktail-row__name {
  font-size: var(--ds-t-3);
  font-weight: 600;
  line-height: 1.35;
  overflow-wrap: anywhere;
}

.cocktail-row__link:hover .cocktail-row__name {
  text-decoration: underline;
  text-underline-offset: 3px;
}

.cocktail-row__detail {
  color: var(--ds-text-2);
  font-size: var(--ds-t-2);
  line-height: 1.35;
  overflow-wrap: anywhere;
}
</style>
