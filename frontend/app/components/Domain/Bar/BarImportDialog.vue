<template>
  <BarDialog
    v-model="open"
    :title="$t('bar.import-title')"
    :action-label="importing ? $t('bar.importing') : $t('bar.import')"
    :busy="importing"
    :ready="!!link.trim()"
    @submit="submit"
  >
    <label class="bar-field">
      <span class="bar-field__label">{{ $t("bar.import-link") }}</span>
      <input
        v-model="link"
        type="url"
        class="bar-field__input"
        maxlength="2000"
        autocomplete="off"
        autofocus
        :aria-invalid="error ? 'true' : undefined"
        :aria-describedby="error ? errorId : undefined"
      >
    </label>
    <p v-if="error" :id="errorId" class="bar-field__error" role="alert">
      {{ error }}
    </p>
  </BarDialog>
</template>

<script setup lang="ts">
import { useId } from "vue";
import BarDialog from "./BarDialog.vue";
import type { ImportResult } from "~/composables/use-bar";
import { isWebLink } from "~/lib/bar/cocktails";
import type { BarCocktailOut } from "~/lib/api/types/household";

const props = defineProps<{
  importCocktail: (url: string) => Promise<ImportResult>;
}>();

const emit = defineEmits<{
  (e: "imported", cocktail: BarCocktailOut, alreadyThere: boolean): void;
}>();

const open = defineModel<boolean>({ default: false });
const i18n = useI18n();
const errorId = useId();

const link = ref("");
const error = ref("");
const importing = ref(false);

watch(open, (isOpen) => {
  if (isOpen) {
    link.value = "";
    error.value = "";
  }
});

/** A failure stays here, next to the link, which is kept so it can be corrected. */
async function submit() {
  const url = link.value.trim();
  error.value = isWebLink(url) ? "" : i18n.t("bar.link-error");
  if (error.value) {
    return;
  }
  importing.value = true;
  try {
    const result = await props.importCocktail(url);
    if ("error" in result) {
      error.value = result.error;
      return;
    }
    open.value = false;
    emit("imported", result.cocktail, result.alreadyThere);
  }
  finally {
    importing.value = false;
  }
}
</script>
