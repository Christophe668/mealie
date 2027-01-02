<template>
  <li>
    <button type="button" class="bottle-tile ds-focus" @click="$emit('open', bottle)">
      <span class="bottle-tile__photo" :class="{ 'bottle-tile__photo--none': !bottle.image }">
        <img v-if="bottle.image" :src="bottleSmallImage(bottle.id, bottle.image)" alt="" loading="lazy">
        <DsIcon v-else name="bottle" :size="40" />
      </span>
      <span class="bottle-tile__name">{{ bottle.name }}</span>
      <span v-if="bottle.level === 'low'" class="bottle-tile__low">{{ $t("bar.level.low") }}</span>
    </button>
  </li>
</template>

<script setup lang="ts">
import DsIcon from "~/components/Design/DsIcon.vue";
import { useStaticRoutes } from "~/composables/api";
import type { BarBottleOut } from "~/lib/api/types/household";

defineProps<{ bottle: BarBottleOut }>();
defineEmits<{ (e: "open", bottle: BarBottleOut): void }>();

const { bottleSmallImage } = useStaticRoutes();
</script>

<style scoped>
.bottle-tile {
  display: flex;
  flex-direction: column;
  gap: 2px;
  width: 100%;
  padding: 0;
  border: 0;
  border-radius: var(--ds-radius-card);
  background: none;
  color: var(--ds-text);
  font: inherit;
  text-align: left;
  cursor: pointer;
}

/* White in both themes: most pictures are cut out on white. */
.bottle-tile__photo {
  display: grid;
  place-items: center;
  width: 100%;
  aspect-ratio: 4 / 5;
  margin-bottom: 4px;
  overflow: hidden;
  border: 1px solid var(--ds-border);
  border-radius: var(--ds-radius-card);
  background: #fff;
}

.bottle-tile__photo--none {
  background: var(--ds-surface);
  color: var(--ds-text-2);
}

/* The whole bottle, never cropped. */
.bottle-tile__photo img {
  width: 100%;
  height: 100%;
  min-height: 0;
  padding: var(--ds-space);
  object-fit: contain;
}

.bottle-tile__name {
  display: -webkit-box;
  overflow: hidden;
  font-size: var(--ds-t-2);
  font-weight: 600;
  line-height: 1.3;
  overflow-wrap: anywhere;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
  line-clamp: 2;
}

.bottle-tile__low {
  color: var(--ds-soon);
  font-size: var(--ds-t-1);
  font-weight: 600;
}
</style>
