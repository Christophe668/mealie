<template>
  <!-- One bottle: what it is, and what one does with it most, a tap away. Everything else is in its form. -->
  <DsSheet v-model="open" :title="bottle?.name ?? ''">
    <template v-if="bottle">
      <div class="bottle-sheet__about">
        <img v-if="bottle.image" :src="bottleSmallImage(bottle.id, bottle.image)" alt="" class="bottle-sheet__photo">
        <div class="bottle-sheet__facts">
          <p class="bottle-sheet__kind">
            {{ bottle.kind }}
          </p>
          <p v-if="bottle.openedOn">
            {{ $t("bar.opened-ago", { when: relativeAgo(bottle.openedOn, today, $i18n.locale) }) }}
          </p>
          <p v-if="bottle.note" class="bottle-sheet__note">
            {{ bottle.note }}
          </p>
        </div>
      </div>

      <div class="bottle-sheet__levels" role="group" :aria-label="$t('bar.bottle-level')">
        <button
          v-for="level in BOTTLE_LEVELS"
          :key="level"
          type="button"
          class="bottle-sheet__level ds-focus"
          :aria-pressed="bottle.level === level"
          @click="setLevel(level)"
        >
          {{ $t(`bar.level.${level}`) }}
        </button>
      </div>

      <button type="button" class="ds-sheet__action" @click="emit('opened', bottle)">
        <DsIcon name="check" :size="20" />
        {{ $t("bar.opened-today") }}
      </button>
      <button type="button" class="ds-sheet__action" @click="leave('edit')">
        <DsIcon name="edit" :size="20" />
        {{ $t("bar.edit") }}
      </button>
      <button type="button" class="ds-sheet__action ds-sheet__action--danger" @click="leave('remove')">
        <DsIcon name="delete" :size="20" />
        {{ $t("bar.remove") }}
      </button>
    </template>
  </DsSheet>
</template>

<script setup lang="ts">
import DsIcon from "~/components/Design/DsIcon.vue";
import DsSheet from "~/components/Design/DsSheet.vue";
import { useStaticRoutes } from "~/composables/api";
import { relativeAgo } from "~/composables/use-today";
import { BOTTLE_LEVELS } from "~/lib/bar/bottles";
import type { BarBottleOut, BottleLevel } from "~/lib/api/types/household";

const props = defineProps<{
  bottle: BarBottleOut | null;
  today: Date;
}>();

const emit = defineEmits<{
  (e: "edit" | "opened" | "remove", bottle: BarBottleOut): void;
  (e: "level", bottle: BarBottleOut, level: BottleLevel): void;
}>();

const open = defineModel<boolean>({ default: false });
const { bottleSmallImage } = useStaticRoutes();

function setLevel(level: BottleLevel) {
  if (props.bottle && props.bottle.level !== level) {
    emit("level", props.bottle, level);
  }
}

async function leave(event: "edit" | "remove") {
  const { bottle } = props;
  open.value = false;
  // Closing gives focus back to the bottle first, so the form that opens next returns it there too.
  await nextTick();
  await nextTick();
  if (bottle) {
    emit(event, bottle);
  }
}
</script>

<style scoped>
.bottle-sheet__about {
  display: flex;
  gap: calc(var(--ds-space) * 2);
  margin: calc(var(--ds-space) * 1.5) 0 calc(var(--ds-space) * 2);
}

.bottle-sheet__photo {
  flex: none;
  width: 96px;
  height: 120px;
  padding: 6px;
  border: 1px solid var(--ds-border);
  border-radius: var(--ds-radius-card);
  background: #fff;
  object-fit: contain;
}

.bottle-sheet__facts {
  display: flex;
  flex-direction: column;
  gap: calc(var(--ds-space) * 0.5);
  min-width: 0;
  color: var(--ds-text-2);
  font-size: var(--ds-t-2);
  overflow-wrap: anywhere;
}

.bottle-sheet__facts p {
  margin: 0;
}

.bottle-sheet__facts .bottle-sheet__kind {
  color: var(--ds-text);
  font-size: var(--ds-t-3);
}

.bottle-sheet__kind::first-letter {
  text-transform: uppercase;
}

.bottle-sheet__note {
  white-space: pre-line;
}

.bottle-sheet__levels {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 4px;
  margin-bottom: calc(var(--ds-space) * 1.5);
  padding: 4px;
  border-radius: var(--ds-radius-card);
  background: var(--ds-bg);
}

.bottle-sheet__level {
  min-height: 44px;
  padding: 0 4px;
  border: 0;
  border-radius: var(--ds-radius-ctl);
  background: none;
  color: var(--ds-text);
  font: inherit;
  font-size: var(--ds-t-2);
  font-weight: 600;
  cursor: pointer;
}

.bottle-sheet__level[aria-pressed="true"] {
  background: var(--ds-text);
  color: var(--ds-bg);
}
</style>
