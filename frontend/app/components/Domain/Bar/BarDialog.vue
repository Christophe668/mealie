<template>
  <!-- The frame every bar form shares: title, fields, Cancel and one main action. Stays open while busy. -->
  <v-dialog v-model="open" max-width="560" scrollable :persistent="busy" :aria-label="title">
    <form class="bar-dialog" novalidate @submit.prevent="submit">
      <h2 class="bar-dialog__title">
        {{ title }}
      </h2>
      <slot />
      <div class="bar-dialog__actions">
        <DsButton variant="line" :disabled="busy" @click="open = false">
          {{ $t("bar.cancel") }}
        </DsButton>
        <DsButton variant="dark" type="submit" :disabled="busy || !ready">
          {{ actionLabel }}
        </DsButton>
      </div>
    </form>
  </v-dialog>
</template>

<script setup lang="ts">
import DsButton from "~/components/Design/DsButton.vue";
import { useFocusReturn } from "~/composables/use-focus-return";

const props = withDefaults(defineProps<{
  title: string;
  actionLabel: string;
  busy?: boolean;
  /** Whether there is enough to submit. */
  ready?: boolean;
}>(), {
  busy: false,
  ready: true,
});

const emit = defineEmits<{ (e: "submit"): void }>();

const open = defineModel<boolean>({ default: false });
// Opened through v-model, so Vuetify has no activator to give focus back to.
useFocusReturn(open);

function submit() {
  if (!props.busy && props.ready) {
    emit("submit");
  }
}
</script>

<style scoped>
.bar-dialog {
  display: flex;
  flex-direction: column;
  gap: calc(var(--ds-space) * 2);
  padding: calc(var(--ds-space) * 3);
  overflow-y: auto;
  background: var(--ds-surface);
  border: 1px solid var(--ds-border);
  border-radius: var(--ds-radius-card);
  color: var(--ds-text);
  font-family: var(--ds-font);
}

.bar-dialog__title {
  margin: 0;
  font-size: var(--ds-t-5);
  font-weight: 700;
  font-variation-settings: "wdth" 92;
  letter-spacing: -0.02em;
  line-height: 1.15;
  overflow-wrap: anywhere;
}

.bar-dialog__actions {
  display: flex;
  justify-content: flex-end;
  gap: var(--ds-space);
  margin-top: var(--ds-space);
}

/* Fields, for the slot: <label class="bar-field"> <span class="bar-field__label"> and an .bar-field__input. */
.bar-dialog :deep(.bar-field) {
  display: flex;
  flex-direction: column;
  gap: calc(var(--ds-space) * 0.5);
  min-width: 0;
}

.bar-dialog :deep(.bar-field__label) {
  color: var(--ds-text-2);
  font-size: var(--ds-t-1);
  font-weight: 500;
}

.bar-dialog :deep(.bar-field__hint) {
  color: var(--ds-text-2);
  font-size: var(--ds-t-1);
}

.bar-dialog :deep(.bar-field__error) {
  margin: 0;
  color: var(--ds-missing);
  font-size: var(--ds-t-1);
  font-weight: 600;
}

.bar-dialog :deep(.bar-field__input) {
  width: 100%;
  min-height: 44px;
  padding: var(--ds-space) calc(var(--ds-space) * 1.25);
  border: 1px solid var(--ds-border);
  border-radius: var(--ds-radius-ctl);
  background: var(--ds-bg);
  color: var(--ds-text);
  color-scheme: light;
  font: inherit;
  font-size: var(--ds-t-2);
  appearance: auto;
}

.bar-dialog :deep(textarea.bar-field__input) {
  resize: vertical;
}

.bar-dialog :deep(.bar-field__input[aria-invalid="true"]) {
  border-color: var(--ds-missing);
}

.bar-dialog :deep(.bar-field__input:focus-visible) {
  border-color: var(--ds-text);
  outline: 2px solid var(--ds-text);
  outline-offset: 1px;
}

:global(.v-theme--dark) .bar-dialog :deep(.bar-field__input) {
  /* Native date pickers and select arrows follow the theme. */
  color-scheme: dark;
}

@media (max-width: 599px) {
  .bar-dialog {
    padding: calc(var(--ds-space) * 2);
  }
}
</style>
