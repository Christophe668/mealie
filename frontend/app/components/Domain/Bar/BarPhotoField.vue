<template>
  <div class="bar-field">
    <span class="bar-field__label">{{ $t("bar.photo") }}</span>
    <div class="photo-field">
      <img v-if="preview" :src="preview" alt="" class="photo-field__preview">
      <!-- The native file button can't be translated or styled, so the label is the button. On a phone it
           offers the camera as well as the gallery. -->
      <label class="photo-field__file">
        <input type="file" accept="image/*" @change="choose">
        <span>{{ preview ? $t("bar.change-photo") : $t("bar.choose-photo") }}</span>
      </label>
      <DsButton v-if="preview" variant="line" @click="remove">
        {{ $t("bar.remove-photo") }}
      </DsButton>
      <span v-if="photo" class="photo-field__name" role="status">{{ photo.name }}</span>
    </div>
  </div>
</template>

<script setup lang="ts">
import DsButton from "~/components/Design/DsButton.vue";
import type { PhotoChange } from "~/composables/use-bar";

const props = defineProps<{
  /** Address of the saved photo; null when there is none. */
  saved: string | null;
}>();

const photo = defineModel<PhotoChange>();

/** The photo as it will be once saved. */
const preview = ref<string | null>(null);
watch([photo, () => props.saved], ([change, saved], _old, onCleanup) => {
  if (!change) {
    preview.value = change === null ? null : saved;
    return;
  }
  const url = URL.createObjectURL(change);
  preview.value = url;
  onCleanup(() => URL.revokeObjectURL(url));
}, { immediate: true });

function choose(event: Event) {
  const input = event.target as HTMLInputElement;
  const file = input.files?.[0];
  if (file) {
    photo.value = file;
    // so the same file can be chosen again after "Remove"
    input.value = "";
  }
}

function remove() {
  // without a saved photo there is nothing to take away on the server
  photo.value = props.saved ? null : undefined;
}
</script>

<style scoped>
.photo-field {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--ds-space);
}

/* White in both themes: most bottle pictures are cut out on white. */
.photo-field__preview {
  width: 72px;
  height: 88px;
  border: 1px solid var(--ds-border);
  border-radius: var(--ds-radius-ctl);
  background: #fff;
  object-fit: contain;
}

.photo-field__file {
  position: relative;
  display: inline-flex;
  align-items: center;
  min-height: 40px;
  padding: 0 calc(var(--ds-space) * 1.75);
  border: 1px solid var(--ds-border);
  border-radius: var(--ds-radius-ctl);
  font-size: var(--ds-t-2);
  font-weight: 600;
  cursor: pointer;
}

.photo-field__file:focus-within {
  outline: 2px solid var(--ds-text);
  outline-offset: 2px;
}

.photo-field__file input {
  position: absolute;
  inset: 0;
  width: 100%;
  opacity: 0;
  cursor: pointer;
}

.photo-field__name {
  min-width: 0;
  color: var(--ds-text-2);
  font-size: var(--ds-t-2);
  overflow-wrap: anywhere;
}
</style>
