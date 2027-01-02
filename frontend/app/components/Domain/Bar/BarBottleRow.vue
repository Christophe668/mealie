<template>
  <li class="bottle-row">
    <!-- The whole row opens the editor; the menu holds the quick actions. -->
    <button type="button" class="bottle-row__main ds-focus" @click="$emit('edit', bottle)">
      <span class="bottle-row__photo">
        <img v-if="bottle.image" :src="bottleSmallImage(bottle.id, bottle.image)" alt="" loading="lazy">
        <DsIcon v-else name="bottle" :size="24" />
      </span>
      <span class="bottle-row__text">
        <span class="bottle-row__name">{{ bottle.name }}</span>
        <span v-if="meta" class="bottle-row__meta">{{ meta }}</span>
      </span>
      <span v-if="bottle.level !== 'out'" class="bottle-row__level" :class="`bottle-row__level--${bottle.level}`">
        {{ $t(`bar.level.${bottle.level}`) }}
      </span>
    </button>
    <AppShellMenu
      class="bottle-row__menu"
      :items="actions"
      :label="$t('bar.actions-for', { name: bottle.name })"
      :trigger-label="$t('bar.actions-for', { name: bottle.name })"
      trigger-class="bottle-row__more ds-focus"
      placement="bottom-end"
    >
      <template #trigger>
        <DsIcon name="dotsVertical" :size="20" />
      </template>
    </AppShellMenu>
  </li>
</template>

<script setup lang="ts">
import DsIcon from "~/components/Design/DsIcon.vue";
import AppShellMenu from "~/components/Layout/AppShellMenu.vue";
import { useStaticRoutes } from "~/composables/api";
import { relativeAgo } from "~/composables/use-today";
import { BOTTLE_LEVELS } from "~/lib/bar/bottles";
import type { BarBottleOut, BottleLevel } from "~/lib/api/types/household";
import type { AppShellMenuItem } from "~/types/application-types";

const props = defineProps<{
  bottle: BarBottleOut;
  today: Date;
}>();

const emit = defineEmits<{
  (e: "edit" | "opened" | "remove", bottle: BarBottleOut): void;
  (e: "level", bottle: BarBottleOut, level: BottleLevel): void;
}>();

const i18n = useI18n();
const { bottleSmallImage } = useStaticRoutes();

/** A finished bottle is listed away from its kind, so it says what it is; the others say when they were opened. */
const meta = computed(() => {
  if (props.bottle.level === "out") {
    return props.bottle.kind;
  }
  if (!props.bottle.openedOn) {
    return "";
  }
  return i18n.t("bar.opened-ago", { when: relativeAgo(props.bottle.openedOn, props.today, i18n.locale.value) });
});

const actions = computed<AppShellMenuItem[]>(() => [
  ...BOTTLE_LEVELS.map(level => ({
    key: level,
    label: i18n.t(`bar.level.${level}`),
    icon: "glassCocktail" as const,
    checked: props.bottle.level === level,
    onSelect: () => emit("level", props.bottle, level),
  })),
  { key: "opened", label: i18n.t("bar.opened-today"), icon: "check", onSelect: () => emit("opened", props.bottle), dividerBefore: true },
  { key: "remove", label: i18n.t("bar.remove"), icon: "delete", onSelect: () => emit("remove", props.bottle), dividerBefore: true },
]);
</script>

<style scoped>
.bottle-row {
  display: flex;
  align-items: center;
  min-height: 52px;
  border-bottom: 1px solid var(--ds-border);
}

.bottle-row:last-child {
  border-bottom: 0;
}

.bottle-row__main {
  display: flex;
  flex: 1;
  align-items: center;
  gap: calc(var(--ds-space) * 1.5);
  min-width: 0;
  min-height: 52px;
  padding: var(--ds-space) var(--ds-space) var(--ds-space) calc(var(--ds-space) * 0.5);
  border: 0;
  border-radius: var(--ds-radius-ctl);
  background: none;
  color: var(--ds-text);
  font: inherit;
  text-align: left;
  cursor: pointer;
}

.bottle-row__photo {
  display: grid;
  flex: none;
  place-items: center;
  width: 44px;
  height: 56px;
  overflow: hidden;
  border-radius: var(--ds-radius-ctl);
  background: var(--ds-bg);
  color: var(--ds-text-2);
}

/* The whole bottle, never cropped. White in both themes: most pictures are cut out on white. */
.bottle-row__photo img {
  width: 44px;
  height: 56px;
  padding: 2px;
  background: #fff;
  object-fit: contain;
}

.bottle-row__text {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.bottle-row__name {
  font-size: var(--ds-t-3);
  line-height: 1.35;
  overflow-wrap: anywhere;
}

.bottle-row__meta {
  color: var(--ds-text-2);
  font-size: var(--ds-t-1);
  line-height: 1.3;
}

.bottle-row__level {
  flex: none;
  color: var(--ds-text-2);
  font-size: var(--ds-t-2);
}

.bottle-row__level--low {
  color: var(--ds-soon);
  font-weight: 600;
}

.bottle-row :deep(.bottle-row__more) {
  display: inline-flex;
  flex: none;
  align-items: center;
  justify-content: center;
  width: 44px;
  height: 44px;
  padding: 0;
  border: 0;
  border-radius: var(--ds-radius-ctl);
  background: none;
  color: var(--ds-text-2);
  cursor: pointer;
}

.bottle-row :deep(.bottle-row__more:hover) {
  color: var(--ds-text);
}

/* The open menu floats over the rows below it. */
.bottle-row__menu :deep(.ds-menu__list) {
  z-index: 3;
}
</style>
