<template>
  <!-- A section that starts closed, behind its own title. -->
  <section class="bar-fold">
    <h2 class="bar-fold__heading">
      <button type="button" class="bar-fold__toggle ds-focus" :aria-expanded="open ? 'true' : 'false'" @click="open = !open">
        {{ title }}
        <span class="bar-fold__count">{{ count }}</span>
        <DsIcon name="chevronDown" :size="20" class="bar-fold__chevron" :class="{ 'bar-fold__chevron--up': open }" />
      </button>
    </h2>
    <slot v-if="open" />
  </section>
</template>

<script setup lang="ts">
import DsIcon from "~/components/Design/DsIcon.vue";

defineProps<{
  title: string;
  count: number;
}>();

const open = defineModel<boolean>({ default: false });
</script>

<style scoped>
.bar-fold__heading {
  margin: 0;
}

.bar-fold__toggle {
  display: flex;
  align-items: center;
  gap: var(--ds-space);
  width: 100%;
  min-height: 48px;
  padding: 0;
  border: 0;
  border-radius: var(--ds-radius-ctl);
  background: none;
  color: var(--ds-text);
  font: inherit;
  font-size: var(--ds-t-4);
  font-weight: 700;
  font-variation-settings: "wdth" 92;
  letter-spacing: -0.01em;
  text-align: left;
  cursor: pointer;
}

.bar-fold__count {
  color: var(--ds-text-2);
  font-size: var(--ds-t-2);
  font-weight: 500;
  font-variant-numeric: tabular-nums;
}

.bar-fold__chevron {
  margin-left: auto;
  color: var(--ds-text-2);
}

.bar-fold__chevron--up {
  transform: rotate(180deg);
}
</style>
