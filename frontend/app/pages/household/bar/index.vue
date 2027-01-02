<template>
  <div class="bar-page" :class="{ 'bar-page--bottles': tab === 'bottles' }">
    <!-- Polite announcements: loading, then nothing once the bar is on screen. -->
    <p class="bar-page__sr" role="status">
      {{ loading && !bottles.length && !cocktails.length ? $t("bar.loading") : "" }}
    </p>
    <p v-if="failed" class="bar-page__failed" role="alert">
      {{ $t("bar.load-failed") }}
      <button type="button" class="bar-page__retry ds-focus" @click="refresh">
        {{ $t("bar.try-again") }}
      </button>
    </p>

    <div class="bar-page__head">
      <nav class="bar-page__tabs" :aria-label="$t('bar.title')">
        <NuxtLink
          v-for="entry in tabs"
          :key="entry.key"
          :to="entry.to"
          class="bar-page__tab ds-focus"
          :aria-current="tab === entry.key ? 'page' : undefined"
        >
          {{ entry.label }}
        </NuxtLink>
      </nav>
      <DsButton v-if="tab === 'bottles' && bottles.length" icon="createAlt" @click="openBottle(null)">
        {{ $t("bar.add") }}
      </DsButton>
      <AppShellMenu
        v-else-if="tab === 'cocktails' && cocktails.length"
        :items="addCocktailItems"
        :label="$t('bar.add')"
        trigger-class="bar-page__add ds-focus"
        placement="bottom-end"
      >
        <template #trigger>
          <DsIcon name="createAlt" :size="18" />
          {{ $t("bar.add") }}
        </template>
      </AppShellMenu>
    </div>

    <template v-if="tab === 'cocktails'">
      <template v-if="cocktails.length">
        <label class="bar-page__search">
          <span class="bar-page__sr">{{ $t("bar.search") }}</span>
          <DsIcon name="search" :size="18" class="bar-page__search-icon" />
          <input
            v-model="query"
            type="search"
            class="bar-page__search-input"
            :placeholder="$t('bar.search')"
            autocomplete="off"
            enterkeyhint="search"
          >
        </label>
        <BarCocktailList :cocktails="cocktails" :query="query" />
      </template>
      <div v-else-if="!loading && !failed" class="bar-page__empty">
        <p class="bar-page__empty-title">
          {{ $t("bar.no-cocktails-title") }}
        </p>
        <p class="bar-page__empty-text ds-muted">
          {{ $t("bar.no-cocktails-text") }}
        </p>
        <div class="bar-page__empty-actions">
          <DsButton variant="dark" @click="importing = true">
            {{ $t("bar.from-a-link") }}
          </DsButton>
          <DsButton variant="line" @click="writing = true">
            {{ $t("bar.write-it-myself") }}
          </DsButton>
        </div>
      </div>
    </template>

    <template v-if="tab === 'bottles'">
      <BarBottleList
        v-if="bottles.length"
        :bottles="bottles"
        @open="showBottle"
      />
      <DsEmpty
        v-else-if="!loading && !failed"
        :title="$t('bar.no-bottles-title')"
        :text="$t('bar.no-bottles-text')"
        :action="{ label: $t('bar.add-bottle'), onClick: () => openBottle(null) }"
      />
    </template>

    <BarBottleSheet
      v-model="sheet.open"
      :bottle="shownBottle"
      :today="today"
      @edit="openBottle"
      @level="(bottle, level) => setLevel(bottle.id, level)"
      @opened="bottle => markOpened(bottle.id)"
      @remove="remove"
    />
    <BarBottleDialog
      v-model="bottleEditor.open"
      :bottle="bottleEditor.bottle"
      :kinds="bottles.map(bottle => bottle.kind)"
      :save="saveBottle"
    />
    <BarCocktailDialog v-model="writing" :cocktail="null" :save="saveCocktail" />
    <BarImportDialog v-model="importing" :import-cocktail="importCocktail" @imported="openImported" />
  </div>
</template>

<script setup lang="ts">
import DsButton from "~/components/Design/DsButton.vue";
import DsEmpty from "~/components/Design/DsEmpty.vue";
import DsIcon from "~/components/Design/DsIcon.vue";
import BarBottleDialog from "~/components/Domain/Bar/BarBottleDialog.vue";
import BarBottleList from "~/components/Domain/Bar/BarBottleList.vue";
import BarBottleSheet from "~/components/Domain/Bar/BarBottleSheet.vue";
import BarCocktailDialog from "~/components/Domain/Bar/BarCocktailDialog.vue";
import BarCocktailList from "~/components/Domain/Bar/BarCocktailList.vue";
import BarImportDialog from "~/components/Domain/Bar/BarImportDialog.vue";
import AppShellMenu from "~/components/Layout/AppShellMenu.vue";
import { useAppShellTitle } from "~/composables/use-app-shell-title";
import { useBar, type PhotoChange } from "~/composables/use-bar";
import { useDayRollover } from "~/composables/use-day-rollover";
import { alert } from "~/composables/use-toast";
import type { BarBottleCreate, BarBottleOut, BarCocktailCreate, BarCocktailOut } from "~/lib/api/types/household";
import type { AppShellMenuItem } from "~/types/application-types";

definePageMeta({
  middleware: ["auth"],
});

const i18n = useI18n();
const route = useRoute();
const router = useRouter();

useAppShellTitle(() => i18n.t("bar.title"));
useSeoMeta({ title: () => i18n.t("bar.title") });

const today = useDayRollover();
const {
  bottles, cocktails, loading, failed, refresh,
  addBottle, updateBottle, removeBottle, restoreBottle, setLevel, markOpened,
  createCocktail, importCocktail,
} = useBar();

// The tab lives in the URL, so Back and a shared link land on the same one.
const tab = computed(() => (route.query.tab === "bottles" ? "bottles" : "cocktails"));
const tabs = computed(() => [
  { key: "cocktails", label: i18n.t("bar.cocktails"), to: "/household/bar" },
  { key: "bottles", label: i18n.t("bar.bottles"), to: "/household/bar?tab=bottles" },
]);

// =====================================================
// Cocktails

const query = ref("");
const importing = ref(false);
const writing = ref(false);

const addCocktailItems = computed<AppShellMenuItem[]>(() => [
  { key: "link", label: i18n.t("bar.from-a-link"), icon: "link", onSelect: () => (importing.value = true) },
  { key: "write", label: i18n.t("bar.write-it-myself"), icon: "edit", onSelect: () => (writing.value = true) },
]);

const openCocktail = (cocktail: BarCocktailOut) => router.push(`/household/bar/${cocktail.id}`);

async function saveCocktail(data: BarCocktailCreate, photo: PhotoChange) {
  const cocktail = await createCocktail(data, photo);
  if (cocktail) {
    openCocktail(cocktail);
  }
  return !!cocktail;
}

function openImported(cocktail: BarCocktailOut, alreadyThere: boolean) {
  if (alreadyThere) {
    alert.info(i18n.t("bar.already-imported", { name: cocktail.name }));
  }
  openCocktail(cocktail);
}

// =====================================================
// Bottles

// By id, so the sheet shows each change as soon as it is saved.
const sheet = reactive({ open: false, id: "" });
const shownBottle = computed(() => bottles.value.find(bottle => bottle.id === sheet.id) ?? null);

function showBottle(bottle: BarBottleOut) {
  sheet.id = bottle.id;
  sheet.open = true;
}

const bottleEditor = reactive({ open: false, bottle: null as BarBottleOut | null });

function openBottle(bottle: BarBottleOut | null) {
  bottleEditor.bottle = bottle;
  bottleEditor.open = true;
}

// "?add=1" (the "+" menu's "Add a bottle") opens the form, also when already on the page.
watch(
  () => route.query.add,
  (value) => {
    if (value) {
      openBottle(null);
      // Drop the flag, so choosing it again opens the form again.
      router.replace({ query: { ...route.query, add: undefined } });
    }
  },
  { immediate: true },
);

async function saveBottle(data: BarBottleCreate, photo: PhotoChange) {
  const { bottle } = bottleEditor;
  return !!(bottle ? await updateBottle(bottle.id, data, photo) : await addBottle(data, photo));
}

async function remove(bottle: BarBottleOut) {
  if (!(await removeBottle(bottle.id))) {
    return;
  }
  // One-shot: a second press (or a double-click) must not put the bottle back twice.
  let undone = false;
  alert.info(i18n.t("bar.removed", { name: bottle.name }), undefined, {
    timeout: 4000,
    action: {
      message: i18n.t("general.undo"),
      onClick: () => {
        if (undone) {
          return;
        }
        undone = true;
        restoreBottle(bottle);
      },
    },
  });
}
</script>

<style scoped>
.bar-page {
  display: flex;
  flex-direction: column;
  gap: calc(var(--ds-space) * 2);
  max-width: 760px;
}

.bar-page--bottles {
  max-width: none;
}

.bar-page__sr {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip-path: inset(50%);
  white-space: nowrap;
}

.bar-page__failed {
  margin: 0;
  font-size: var(--ds-t-2);
  font-weight: 600;
}

.bar-page__retry {
  padding: 0;
  border: 0;
  border-radius: var(--ds-radius-ctl);
  background: none;
  color: var(--ds-text);
  font: inherit;
  text-decoration: underline;
  text-underline-offset: 3px;
  cursor: pointer;
}

.bar-page__head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: var(--ds-space);
}

.bar-page__tabs {
  display: flex;
  gap: calc(var(--ds-space) * 0.75);
}

.bar-page__tab {
  display: inline-flex;
  align-items: center;
  min-height: 44px;
  padding: 0 calc(var(--ds-space) * 1.75);
  border: 1px solid var(--ds-border);
  border-radius: 999px;
  background: var(--ds-surface);
  color: var(--ds-text);
  font-size: var(--ds-t-2);
  font-weight: 600;
  text-decoration: none;
}

.bar-page__tab[aria-current="page"] {
  border-color: var(--ds-text);
  background: var(--ds-text);
  color: var(--ds-surface);
}

/* The menu's trigger, dressed as the primary DsButton next to it on the other tab. */
.bar-page__head :deep(.bar-page__add) {
  display: inline-flex;
  align-items: center;
  gap: var(--ds-space);
  min-height: calc(var(--ds-space) * 5);
  padding: calc(var(--ds-space) * 1.25) calc(var(--ds-space) * 1.75);
  border: 1px solid transparent;
  border-radius: var(--ds-radius-ctl);
  background: var(--ds-accent);
  color: var(--ds-accent-text);
  font: inherit;
  font-size: var(--ds-t-2);
  font-weight: 600;
  line-height: 1.2;
  cursor: pointer;
}

.bar-page__head :deep(.ds-menu__list) {
  z-index: 3;
}

.bar-page__search {
  display: flex;
  align-items: center;
  gap: var(--ds-space);
  min-height: 46px;
  padding: 0 calc(var(--ds-space) * 1.5);
  border: 1px solid var(--ds-border);
  border-radius: var(--ds-radius-card);
  background: var(--ds-surface);
}

.bar-page__search:focus-within {
  border-color: var(--ds-text);
  outline: 2px solid var(--ds-text);
  outline-offset: 2px;
}

.bar-page__search-icon {
  color: var(--ds-text-2);
}

.bar-page__search-input {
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

.bar-page__search-input::placeholder {
  color: var(--ds-text-2);
}

.bar-page__empty {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: var(--ds-space);
  padding: calc(var(--ds-space) * 3);
  border: 1px dashed var(--ds-border);
  border-radius: var(--ds-radius-card);
}

.bar-page__empty-title {
  margin: 0;
  font-size: var(--ds-t-3);
  font-weight: 600;
}

.bar-page__empty-text {
  margin: 0;
  font-size: var(--ds-t-2);
}

.bar-page__empty-actions {
  display: flex;
  flex-wrap: wrap;
  gap: var(--ds-space);
  margin-top: var(--ds-space);
}
</style>
