<template>
  <BarDialog
    v-model="open"
    :title="bottle ? $t('bar.edit-name', { name: bottle.name }) : $t('bar.add-bottle')"
    :action-label="$t('bar.save')"
    :busy="saving"
    :ready="!!draft.name.trim() && !!draft.kind.trim()"
    @submit="submit"
  >
    <label class="bar-field">
      <span class="bar-field__label">{{ $t("bar.bottle-name") }}</span>
      <input
        v-model="draft.name"
        type="text"
        class="bar-field__input"
        maxlength="100"
        required
        autocomplete="off"
      >
    </label>

    <label class="bar-field">
      <span class="bar-field__label">{{ $t("bar.bottle-kind") }}</span>
      <input
        v-model="draft.kind"
        type="text"
        class="bar-field__input"
        maxlength="100"
        required
        autocomplete="off"
        :list="listId"
      >
      <span class="bar-field__hint">{{ $t("bar.bottle-kind-hint") }}</span>
      <datalist :id="listId">
        <option v-for="kind in suggestions" :key="kind" :value="kind" />
      </datalist>
    </label>

    <label class="bar-field">
      <span class="bar-field__label">{{ $t("bar.bottle-level") }}</span>
      <select v-model="draft.level" class="bar-field__input">
        <option v-for="level in BOTTLE_LEVELS" :key="level" :value="level">
          {{ $t(`bar.level.${level}`) }}
        </option>
      </select>
    </label>

    <label class="bar-field">
      <span class="bar-field__label">{{ $t("bar.opened-on") }}</span>
      <input v-model="draft.openedOn" type="date" class="bar-field__input">
    </label>

    <label class="bar-field">
      <span class="bar-field__label">{{ $t("bar.note") }}</span>
      <textarea v-model="draft.note" rows="2" class="bar-field__input" maxlength="5000" />
    </label>

    <BarPhotoField v-model="photo" :saved="savedPhoto" />
  </BarDialog>
</template>

<script setup lang="ts">
import { useId } from "vue";
import BarDialog from "./BarDialog.vue";
import BarPhotoField from "./BarPhotoField.vue";
import { useStaticRoutes } from "~/composables/api";
import type { PhotoChange } from "~/composables/use-bar";
import { BOTTLE_LEVELS } from "~/lib/bar/bottles";
import { kindSuggestions } from "~/lib/bar/kinds";
import type { BarBottleCreate, BarBottleOut } from "~/lib/api/types/household";

const props = defineProps<{
  /** The bottle being edited; null adds one. */
  bottle: BarBottleOut | null;
  /** Kinds already in this bar. */
  kinds: string[];
  /** Saves the bottle; resolves true on success. It reports its own failure, the dialog only stays open. */
  save: (data: BarBottleCreate, photo: PhotoChange) => Promise<boolean>;
}>();

const open = defineModel<boolean>({ default: false });
const i18n = useI18n();
const { bottleSmallImage } = useStaticRoutes();
const listId = useId();
const suggestions = computed(() => kindSuggestions(i18n.locale.value, props.kinds));

function toDraft(bottle: BarBottleOut | null) {
  return {
    name: bottle?.name ?? "",
    kind: bottle?.kind ?? "",
    level: bottle?.level ?? ("full" as const),
    openedOn: bottle?.openedOn ?? "",
    note: bottle?.note ?? "",
  };
}

// A copy, so a background reload never overwrites typing.
const draft = ref(toDraft(props.bottle));
const photo = ref<PhotoChange>();
const savedPhoto = computed(() => (props.bottle?.image ? bottleSmallImage(props.bottle.id, props.bottle.image) : null));
watch(open, (isOpen) => {
  if (isOpen) {
    draft.value = toDraft(props.bottle);
    photo.value = undefined;
  }
});

const saving = ref(false);

/** Closes only once the save went through; a failed save keeps the dialog and what was typed in it. */
async function submit() {
  saving.value = true;
  try {
    const { name, kind, level, openedOn, note } = draft.value;
    const saved = await props.save({
      name: name.trim(),
      kind: kind.trim(),
      level,
      openedOn: openedOn || null,
      note: note.trim() || null,
    }, photo.value);
    if (saved) {
      open.value = false;
    }
  }
  finally {
    saving.value = false;
  }
}
</script>
