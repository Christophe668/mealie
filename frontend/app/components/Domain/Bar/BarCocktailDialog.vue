<template>
  <BarDialog
    v-model="open"
    :title="cocktail ? $t('bar.edit-name', { name: cocktail.name }) : $t('bar.new-cocktail')"
    :action-label="$t('bar.save')"
    :busy="saving"
    :ready="!!draft.name.trim()"
    @submit="submit"
  >
    <div ref="fields" class="cocktail-form">
      <label class="bar-field">
        <span class="bar-field__label">{{ $t("bar.cocktail-name") }}</span>
        <input
          v-model="draft.name"
          name="name"
          type="text"
          class="bar-field__input"
          maxlength="200"
          required
          autocomplete="off"
        >
      </label>

      <fieldset class="cocktail-form__ingredients">
        <legend class="cocktail-form__legend">
          {{ $t("bar.ingredients") }}
          <span class="bar-field__hint">{{ $t("bar.for-one-drink") }}</span>
        </legend>
        <div
          v-for="(row, index) in draft.rows"
          :key="row.key"
          class="cocktail-form__row"
          role="group"
          :aria-label="$t('bar.ingredient-number', { number: index + 1 })"
        >
          <label class="bar-field">
            <span class="bar-field__label">{{ $t("bar.amount") }}</span>
            <input
              v-model="row.amount"
              type="text"
              inputmode="decimal"
              class="bar-field__input"
              autocomplete="off"
              v-bind="errorProps(row, 'amount')"
            >
          </label>
          <label class="bar-field">
            <span class="bar-field__label">{{ $t("bar.unit") }}</span>
            <input
              v-model="row.unit"
              type="text"
              class="bar-field__input"
              maxlength="100"
              autocomplete="off"
              autocapitalize="off"
            >
          </label>
          <label class="bar-field cocktail-form__name">
            <span class="bar-field__label">{{ $t("bar.ingredient") }}</span>
            <input
              v-model="row.name"
              type="text"
              class="bar-field__input"
              maxlength="100"
              autocomplete="off"
              autocapitalize="off"
              v-bind="errorProps(row, 'name')"
            >
          </label>
          <p v-if="rowErrors.get(row.key)" :id="`${id}-${row.key}`" class="bar-field__error cocktail-form__row-error">
            {{ rowErrors.get(row.key)!.message }}
          </p>
          <div class="cocktail-form__row-foot">
            <label class="cocktail-form__garnish">
              <input v-model="row.optional" type="checkbox">
              {{ $t("bar.garnish") }}
            </label>
            <button
              type="button"
              class="cocktail-form__tool ds-focus"
              :aria-label="$t('bar.move-up')"
              :aria-disabled="index === 0 ? 'true' : undefined"
              @click="move(index, -1, $event)"
            >
              <DsIcon name="chevronDown" :size="20" class="cocktail-form__up" />
            </button>
            <button
              type="button"
              class="cocktail-form__tool ds-focus"
              :aria-label="$t('bar.move-down')"
              :aria-disabled="index === draft.rows.length - 1 ? 'true' : undefined"
              @click="move(index, 1, $event)"
            >
              <DsIcon name="chevronDown" :size="20" />
            </button>
            <button type="button" class="cocktail-form__tool ds-focus" :aria-label="$t('bar.remove-ingredient')" @click="removeRow(index)">
              <DsIcon name="close" :size="20" />
            </button>
          </div>
        </div>
        <DsButton class="cocktail-form__add" variant="line" icon="createAlt" @click="addRow">
          {{ $t("bar.add-ingredient") }}
        </DsButton>
      </fieldset>

      <label class="bar-field">
        <span class="bar-field__label">{{ $t("bar.steps") }}</span>
        <textarea v-model="draft.instructions" rows="4" class="bar-field__input" maxlength="5000" />
        <span class="bar-field__hint">{{ $t("bar.steps-hint") }}</span>
      </label>

      <label class="bar-field">
        <span class="bar-field__label">{{ $t("bar.glass") }}</span>
        <input v-model="draft.glass" type="text" class="bar-field__input" maxlength="100" autocomplete="off">
      </label>

      <div class="bar-field">
        <span class="bar-field__label">{{ $t("bar.photo") }}</span>
        <div class="cocktail-form__photo">
          <!-- The native file button can't be translated or styled, so the label is the button. -->
          <label class="cocktail-form__file">
            <input type="file" accept="image/*" @change="choosePhoto">
            <span>{{ hasPhoto ? $t("bar.change-photo") : $t("bar.choose-photo") }}</span>
          </label>
          <DsButton v-if="hasPhoto" variant="line" @click="removePhoto">
            {{ $t("bar.remove-photo") }}
          </DsButton>
          <span v-if="photo" class="cocktail-form__file-name" role="status">{{ photo.name }}</span>
        </div>
      </div>

      <label class="bar-field">
        <span class="bar-field__label">{{ $t("bar.note") }}</span>
        <textarea v-model="draft.note" rows="2" class="bar-field__input" maxlength="5000" />
      </label>

      <label class="bar-field">
        <span class="bar-field__label">{{ $t("bar.source-link") }}</span>
        <input
          v-model="draft.sourceUrl"
          name="sourceUrl"
          type="url"
          class="bar-field__input"
          maxlength="2000"
          autocomplete="off"
          :aria-invalid="linkInvalid ? 'true' : undefined"
          :aria-describedby="linkInvalid ? `${id}-link` : undefined"
        >
        <span v-if="linkInvalid" :id="`${id}-link`" class="bar-field__error">{{ $t("bar.link-error") }}</span>
      </label>
    </div>
  </BarDialog>
</template>

<script setup lang="ts">
import { nextTick, useId, useTemplateRef } from "vue";
import BarDialog from "./BarDialog.vue";
import DsButton from "~/components/Design/DsButton.vue";
import DsIcon from "~/components/Design/DsIcon.vue";
import type { PhotoChange } from "~/composables/use-bar";
import { formatAmount, isWebLink, parseAmount } from "~/lib/bar/cocktails";
import type { BarCocktailCreate, BarCocktailOut, BarIngredientOut } from "~/lib/api/types/household";

const props = defineProps<{
  /** The cocktail being edited; null adds one. */
  cocktail: BarCocktailOut | null;
  /** Saves it; resolves true on success. It reports its own failure, the dialog only stays open. */
  save: (data: BarCocktailCreate, photo: PhotoChange) => Promise<boolean>;
}>();

const open = defineModel<boolean>({ default: false });
const i18n = useI18n();
const id = useId();
const fields = useTemplateRef<HTMLElement>("fields");

interface Row {
  key: number;
  /** As typed, so "1,5" stays "1,5". */
  amount: string;
  unit: string;
  name: string;
  optional: boolean;
}

let nextKey = 0;
function toRow(ingredient?: BarIngredientOut): Row {
  return {
    key: nextKey++,
    amount: ingredient?.quantity ? formatAmount(ingredient.quantity, i18n.locale.value) : "",
    unit: ingredient?.unit ?? "",
    name: ingredient?.name ?? "",
    optional: ingredient?.optional ?? false,
  };
}

function toDraft(cocktail: BarCocktailOut | null) {
  return {
    name: cocktail?.name ?? "",
    glass: cocktail?.glass ?? "",
    instructions: cocktail?.instructions ?? "",
    note: cocktail?.note ?? "",
    sourceUrl: cocktail?.sourceUrl ?? "",
    rows: cocktail?.ingredients.length ? cocktail.ingredients.map(toRow) : [toRow()],
  };
}

// A copy, so a background reload never overwrites typing.
const draft = ref(toDraft(props.cocktail));
const photo = ref<PhotoChange>();
const tried = ref(false);

watch(open, (isOpen) => {
  if (isOpen) {
    draft.value = toDraft(props.cocktail);
    photo.value = undefined;
    tried.value = false;
  }
});

// =====================================================
// Ingredients

async function addRow() {
  draft.value.rows.push(toRow());
  await nextTick();
  fields.value?.querySelector<HTMLInputElement>("[role=group]:last-of-type input")?.focus();
}

function removeRow(index: number) {
  draft.value.rows.splice(index, 1);
  // the button that was pressed is gone
  fields.value?.querySelector<HTMLElement>(".cocktail-form__add")?.focus();
}

async function move(index: number, by: -1 | 1, event: MouseEvent) {
  const { rows } = draft.value;
  if (index + by < 0 || index + by >= rows.length) {
    return;
  }
  const button = event.currentTarget as HTMLElement;
  rows.splice(index + by, 0, ...rows.splice(index, 1));
  // moving the row in the page drops the focus
  await nextTick();
  button.focus();
}

const isBlank = (row: Row) => !row.amount.trim() && !row.unit.trim() && !row.name.trim();

/** One problem per row, once a save was tried; corrected as it is typed. */
const rowErrors = computed(() => {
  const errors = new Map<number, { field: "amount" | "name"; message: string }>();
  for (const row of tried.value ? draft.value.rows : []) {
    if (parseAmount(row.amount) === undefined) {
      errors.set(row.key, { field: "amount", message: i18n.t("bar.amount-error") });
    }
    else if (!row.name.trim() && !isBlank(row)) {
      errors.set(row.key, { field: "name", message: i18n.t("bar.ingredient-error") });
    }
  }
  return errors;
});

function errorProps(row: Row, field: "amount" | "name") {
  return rowErrors.value.get(row.key)?.field === field
    ? { "aria-invalid": "true" as const, "aria-describedby": `${id}-${row.key}` }
    : {};
}

const linkInvalid = computed(() => {
  const link = draft.value.sourceUrl.trim();
  return tried.value && !!link && !isWebLink(link);
});

// =====================================================
// Photo

const hasPhoto = computed(() => !!photo.value || (photo.value === undefined && !!props.cocktail?.image));

function choosePhoto(event: Event) {
  const file = (event.target as HTMLInputElement).files?.[0];
  if (file) {
    photo.value = file;
  }
}

function removePhoto() {
  // without a saved photo there is nothing to take away on the server
  photo.value = props.cocktail?.image ? null : undefined;
}

// =====================================================
// Saving

const saving = ref(false);

/** Closes only once the save went through; a failed save keeps the dialog and what was typed in it. */
async function submit() {
  tried.value = true;
  if (rowErrors.value.size || linkInvalid.value) {
    await nextTick();
    fields.value?.querySelector<HTMLElement>("[aria-invalid=true]")?.focus();
    return;
  }
  const { name, glass, instructions, note, sourceUrl, rows } = draft.value;
  saving.value = true;
  try {
    const saved = await props.save({
      name: name.trim(),
      glass: glass.trim() || null,
      instructions: instructions.trim() || null,
      note: note.trim() || null,
      sourceUrl: sourceUrl.trim() || null,
      ingredients: rows.filter(row => !isBlank(row)).map(row => ({
        name: row.name.trim(),
        quantity: parseAmount(row.amount) ?? null,
        unit: row.unit.trim() || null,
        optional: row.optional,
      })),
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

<style scoped>
.cocktail-form {
  display: flex;
  flex-direction: column;
  gap: calc(var(--ds-space) * 2);
}

.cocktail-form__ingredients {
  display: flex;
  flex-direction: column;
  gap: calc(var(--ds-space) * 1.5);
  min-width: 0;
  margin: 0;
  padding: 0;
  border: 0;
}

.cocktail-form__legend {
  display: flex;
  align-items: baseline;
  gap: var(--ds-space);
  margin-bottom: var(--ds-space);
  font-size: var(--ds-t-3);
  font-weight: 700;
}

.cocktail-form__legend .bar-field__hint {
  font-weight: 400;
}

.cocktail-form__row {
  display: grid;
  grid-template-columns: 76px 92px minmax(0, 1fr);
  gap: calc(var(--ds-space) * 0.75);
  padding-bottom: var(--ds-space);
  border-bottom: 1px solid var(--ds-border);
}

.cocktail-form__row-error,
.cocktail-form__row-foot {
  grid-column: 1 / -1;
}

/* On a phone, "vermouth rouge" needs a line of its own. */
@media (max-width: 479px) {
  .cocktail-form__row {
    grid-template-columns: 1fr 1fr;
  }

  .cocktail-form__name {
    grid-column: 1 / -1;
  }
}

.cocktail-form__row-foot {
  display: flex;
  align-items: center;
}

.cocktail-form__garnish {
  display: inline-flex;
  align-items: center;
  gap: var(--ds-space);
  min-height: 44px;
  margin-right: auto;
  font-size: var(--ds-t-2);
  cursor: pointer;
}

.cocktail-form__garnish input {
  width: 20px;
  height: 20px;
  accent-color: var(--ds-text);
}

.cocktail-form__tool {
  display: grid;
  place-items: center;
  width: 44px;
  height: 44px;
  padding: 0;
  border: 0;
  border-radius: var(--ds-radius-ctl);
  background: none;
  color: var(--ds-text-2);
  cursor: pointer;
}

.cocktail-form__tool:hover {
  color: var(--ds-text);
}

.cocktail-form__tool[aria-disabled="true"] {
  cursor: default;
  opacity: 0.35;
}

.cocktail-form__up {
  transform: rotate(180deg);
}

.cocktail-form__add {
  align-self: flex-start;
}

.cocktail-form__photo {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: var(--ds-space);
}

.cocktail-form__file {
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

.cocktail-form__file:focus-within {
  outline: 2px solid var(--ds-text);
  outline-offset: 2px;
}

.cocktail-form__file input {
  position: absolute;
  inset: 0;
  width: 100%;
  opacity: 0;
  cursor: pointer;
}

.cocktail-form__file-name {
  min-width: 0;
  color: var(--ds-text-2);
  font-size: var(--ds-t-2);
  overflow-wrap: anywhere;
}
</style>
