<template>
  <div class="bar-page">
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
    </div>

    <template v-if="tab === 'bottles'">
      <BarBottleList
        v-if="bottles.length"
        :bottles="bottles"
        :today="today"
        @edit="openBottle"
        @level="(bottle, level) => setLevel(bottle.id, level)"
        @opened="bottle => markOpened(bottle.id)"
        @remove="remove"
      />
      <DsEmpty
        v-else-if="!loading && !failed"
        :title="$t('bar.no-bottles-title')"
        :text="$t('bar.no-bottles-text')"
        :action="{ label: $t('bar.add-bottle'), onClick: () => openBottle(null) }"
      />
    </template>

    <BarBottleDialog
      v-model="bottleEditor.open"
      :bottle="bottleEditor.bottle"
      :kinds="bottles.map(bottle => bottle.kind)"
      :save="saveBottle"
    />
  </div>
</template>

<script setup lang="ts">
import DsButton from "~/components/Design/DsButton.vue";
import DsEmpty from "~/components/Design/DsEmpty.vue";
import BarBottleDialog from "~/components/Domain/Bar/BarBottleDialog.vue";
import BarBottleList from "~/components/Domain/Bar/BarBottleList.vue";
import { useAppShellTitle } from "~/composables/use-app-shell-title";
import { useBar } from "~/composables/use-bar";
import { useDayRollover } from "~/composables/use-day-rollover";
import { alert } from "~/composables/use-toast";
import type { BarBottleCreate, BarBottleOut } from "~/lib/api/types/household";

definePageMeta({
  middleware: ["auth"],
});

const i18n = useI18n();
const route = useRoute();

useAppShellTitle(() => i18n.t("bar.title"));
useSeoMeta({ title: () => i18n.t("bar.title") });

const today = useDayRollover();
const {
  bottles, cocktails, loading, failed, refresh,
  addBottle, updateBottle, removeBottle, restoreBottle, setLevel, markOpened,
} = useBar();

// The tab lives in the URL, so Back and a shared link land on the same one.
const tab = computed(() => (route.query.tab === "bottles" ? "bottles" : "cocktails"));
const tabs = computed(() => [
  { key: "cocktails", label: i18n.t("bar.cocktails"), to: "/household/bar" },
  { key: "bottles", label: i18n.t("bar.bottles"), to: "/household/bar?tab=bottles" },
]);

// =====================================================
// Bottles

const bottleEditor = reactive({ open: false, bottle: null as BarBottleOut | null });

function openBottle(bottle: BarBottleOut | null) {
  bottleEditor.bottle = bottle;
  bottleEditor.open = true;
}

async function saveBottle(data: BarBottleCreate) {
  const { bottle } = bottleEditor;
  return !!(bottle ? await updateBottle(bottle.id, data) : await addBottle(data));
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
</style>
