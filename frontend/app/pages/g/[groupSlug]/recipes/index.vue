<template>
  <RecipeExplorerPage :links="links" />
</template>

<script setup lang="ts">
import RecipeExplorerPage from "~/components/Domain/Recipe/RecipeExplorerPage/RecipeExplorerPage.vue";
import { useAppShellTitle } from "~/composables/use-app-shell-title";
import { useLoggedInState } from "~/composables/use-logged-in-state";
import type { AppShellMenuItem } from "~/types/application-types";

const i18n = useI18n();
const route = useRoute();
const auth = useMealieAuth();
const { isOwnGroup } = useLoggedInState();
const groupSlug = computed(() => route.params.groupSlug as string);
useAppShellTitle(() => i18n.t("app-shell.recipes"));

/** The old sidebar's recipe destinations. */
const links = computed<AppShellMenuItem[]>(() => {
  const base = `/g/${groupSlug.value}`;
  const items: AppShellMenuItem[] = [
    { key: "cookbooks", label: i18n.t("recipes-links.cookbooks"), icon: "pages", to: `${base}/cookbooks` },
    { key: "categories", label: i18n.t("recipes-links.categories"), icon: "categories", to: `${base}/recipes/categories` },
    { key: "tags", label: i18n.t("recipes-links.tags"), icon: "tags", to: `${base}/recipes/tags` },
    { key: "tools", label: i18n.t("recipes-links.tools"), icon: "tools", to: `${base}/recipes/tools` },
  ];
  const userId = auth.user.value?.id;
  if (isOwnGroup.value && userId) {
    items.push({ key: "favourites", label: i18n.t("recipes-links.favourites"), icon: "heartOutline", to: `/user/${userId}/favorites` });
  }
  items.push(
    { key: "timeline", label: i18n.t("recipes-links.timeline"), icon: "timelineText", to: `${base}/recipes/timeline` },
    { key: "finder", label: i18n.t("recipes-links.finder"), icon: "potSteam", to: `${base}/recipes/finder` },
  );
  return items;
});
</script>
