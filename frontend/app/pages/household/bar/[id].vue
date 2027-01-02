<template>
  <div class="cocktail">
    <p class="cocktail__sr" role="status">
      {{ loading && !cocktail ? $t("bar.loading") : "" }}
    </p>

    <NuxtLink to="/household/bar" class="cocktail__back ds-focus">
      <DsIcon name="chevronLeft" :size="20" />
      {{ $t("bar.back-to-bar") }}
    </NuxtLink>

    <template v-if="cocktail">
      <img v-if="cocktail.image" :src="cocktailImage(cocktail.id, cocktail.image)" alt="" class="cocktail__photo">

      <div class="cocktail__head">
        <p v-if="cocktail.glass" class="cocktail__glass">
          <DsIcon name="glassCocktail" :size="20" />
          <span><span class="cocktail__sr">{{ $t("bar.glass") }}: </span>{{ cocktail.glass }}</span>
        </p>
        <div class="cocktail__actions">
          <DsButton variant="line" icon="edit" @click="editing = true">
            {{ $t("bar.edit") }}
          </DsButton>
          <DsButton variant="line" icon="delete" @click="confirming = true">
            {{ $t("bar.delete") }}
          </DsButton>
        </div>
      </div>

      <section v-if="cocktail.ingredients.length">
        <h2 class="cocktail__title">
          {{ $t("bar.ingredients") }}
          <span class="cocktail__hint">{{ $t("bar.for-one-drink") }}</span>
        </h2>
        <ul class="cocktail__ingredients" role="list">
          <li v-for="(ingredient, index) in cocktail.ingredients" :key="index" class="cocktail__ingredient">
            <span class="cocktail__ingredient-text">
              <strong v-if="measure(ingredient, $i18n.locale)" class="cocktail__measure">{{ measure(ingredient, $i18n.locale) }}</strong>
              {{ ingredient.name }}
              <span v-if="ingredient.optional" class="cocktail__hint">{{ $t("bar.garnish") }}</span>
            </span>
            <span class="cocktail__mark" :class="{ 'cocktail__mark--have': ingredient.available }">
              <DsIcon :name="ingredient.available ? 'check' : 'close'" :size="18" />
              {{ ingredient.available ? $t("bar.have") : $t("bar.missing") }}
            </span>
          </li>
        </ul>
      </section>

      <section v-if="steps.length">
        <h2 class="cocktail__title">
          {{ $t("bar.steps") }}
        </h2>
        <ol v-if="steps.length > 1" class="cocktail__steps">
          <li v-for="(step, index) in steps" :key="index">
            {{ step }}
          </li>
        </ol>
        <p v-else class="cocktail__text">
          {{ steps[0] }}
        </p>
      </section>

      <section v-if="cocktail.note">
        <h2 class="cocktail__title">
          {{ $t("bar.note") }}
        </h2>
        <p class="cocktail__text">
          {{ cocktail.note }}
        </p>
      </section>

      <a v-if="sourceHost" :href="cocktail.sourceUrl!" target="_blank" rel="noopener noreferrer" class="cocktail__source ds-focus">
        {{ $t("bar.source", { host: sourceHost }) }}
      </a>

      <BarCocktailDialog v-model="editing" :cocktail="cocktail" :save="save" />
      <BarDialog
        v-model="confirming"
        :title="$t('bar.delete-title', { name: cocktail.name })"
        :action-label="$t('bar.delete')"
        :busy="deleting"
        @submit="remove"
      >
        <p class="cocktail__text">
          {{ $t("bar.delete-text") }}
        </p>
      </BarDialog>
    </template>

    <p v-else-if="failed" role="alert" class="cocktail__text">
      {{ $t("bar.load-failed") }}
      <button type="button" class="cocktail__retry ds-focus" @click="refresh">
        {{ $t("bar.try-again") }}
      </button>
    </p>
    <DsEmpty v-else-if="!loading && !deleting" :title="$t('bar.not-found-title')" />
  </div>
</template>

<script setup lang="ts">
import DsButton from "~/components/Design/DsButton.vue";
import DsEmpty from "~/components/Design/DsEmpty.vue";
import DsIcon from "~/components/Design/DsIcon.vue";
import BarCocktailDialog from "~/components/Domain/Bar/BarCocktailDialog.vue";
import BarDialog from "~/components/Domain/Bar/BarDialog.vue";
import { useStaticRoutes } from "~/composables/api";
import { useAppShellTitle } from "~/composables/use-app-shell-title";
import { useBar, type PhotoChange } from "~/composables/use-bar";
import { alert } from "~/composables/use-toast";
import { measure } from "~/lib/bar/cocktails";
import type { BarCocktailCreate } from "~/lib/api/types/household";

definePageMeta({
  middleware: ["auth"],
});

const i18n = useI18n();
const route = useRoute();
const router = useRouter();
const { cocktailImage } = useStaticRoutes();

const { cocktails, loading, failed, refresh, updateCocktail, removeCocktail } = useBar();
const id = route.params.id as string;
const cocktail = computed(() => cocktails.value.find(entry => entry.id === id));

const title = computed(() => cocktail.value?.name ?? i18n.t("bar.title"));
useAppShellTitle(title);
useSeoMeta({ title });

const steps = computed(() => (cocktail.value?.instructions ?? "").split("\n").map(step => step.trim()).filter(Boolean));

const sourceHost = computed(() => {
  try {
    return new URL(cocktail.value?.sourceUrl ?? "").hostname.replace(/^www\./, "");
  }
  catch {
    return "";
  }
});

const editing = ref(false);
const confirming = ref(false);
const deleting = ref(false);

const save = async (data: BarCocktailCreate, photo: PhotoChange) => !!(await updateCocktail(id, data, photo));

async function remove() {
  const name = title.value;
  deleting.value = true;
  if (await removeCocktail(id)) {
    // stays "deleting" until the page is left, so it doesn't flash "no longer exists"
    alert.info(i18n.t("bar.deleted", { name }));
    router.push("/household/bar");
    return;
  }
  deleting.value = false;
}
</script>

<style scoped>
.cocktail {
  display: flex;
  flex-direction: column;
  gap: calc(var(--ds-space) * 2.5);
  max-width: 760px;
}

.cocktail__sr {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip-path: inset(50%);
  white-space: nowrap;
}

.cocktail__back {
  display: inline-flex;
  align-items: center;
  align-self: flex-start;
  gap: calc(var(--ds-space) * 0.5);
  min-height: 44px;
  border-radius: var(--ds-radius-ctl);
  color: var(--ds-text-2);
  font-size: var(--ds-t-2);
  font-weight: 600;
  text-decoration: none;
}

.cocktail__back:hover {
  color: var(--ds-text);
}

.cocktail__photo {
  width: 100%;
  aspect-ratio: 16 / 10;
  border-radius: var(--ds-radius-hero);
  object-fit: cover;
}

.cocktail__head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: calc(var(--ds-space) * 1.5);
}

.cocktail__glass {
  display: flex;
  align-items: center;
  gap: var(--ds-space);
  margin: 0;
  color: var(--ds-text-2);
  font-size: var(--ds-t-2);
  overflow-wrap: anywhere;
}

.cocktail__actions {
  display: flex;
  gap: var(--ds-space);
}

.cocktail__title {
  margin: 0 0 var(--ds-space);
  font-size: var(--ds-t-4);
  font-weight: 700;
  font-variation-settings: "wdth" 92;
  letter-spacing: -0.01em;
}

.cocktail__hint {
  margin-left: calc(var(--ds-space) * 0.5);
  color: var(--ds-text-2);
  font-size: var(--ds-t-1);
  font-weight: 400;
  letter-spacing: 0;
}

.cocktail__ingredients {
  margin: 0;
  padding: 0 calc(var(--ds-space) * 2);
  border: 1px solid var(--ds-border);
  border-radius: var(--ds-radius-card);
  background: var(--ds-surface);
  list-style: none;
}

.cocktail__ingredient {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: calc(var(--ds-space) * 1.5);
  min-height: 52px;
  padding: var(--ds-space) 0;
  border-bottom: 1px solid var(--ds-border);
  font-size: var(--ds-t-3);
}

.cocktail__ingredient:last-child {
  border-bottom: 0;
}

.cocktail__ingredient-text {
  min-width: 0;
  overflow-wrap: anywhere;
}

.cocktail__measure {
  font-weight: 650;
}

.cocktail__mark {
  display: inline-flex;
  flex: none;
  align-items: center;
  gap: calc(var(--ds-space) * 0.5);
  color: var(--ds-missing);
  font-size: var(--ds-t-2);
  font-weight: 600;
}

.cocktail__mark--have {
  color: var(--ds-have);
}

.cocktail__steps {
  margin: 0;
  padding-left: calc(var(--ds-space) * 3);
  font-size: var(--ds-t-3);
  line-height: 1.55;
}

.cocktail__steps li + li {
  margin-top: var(--ds-space);
}

.cocktail__text {
  margin: 0;
  font-size: var(--ds-t-3);
  line-height: 1.55;
  white-space: pre-line;
  overflow-wrap: anywhere;
}

.cocktail__source {
  align-self: flex-start;
  border-radius: var(--ds-radius-ctl);
  color: var(--ds-text-2);
  font-size: var(--ds-t-2);
}

.cocktail__retry {
  padding: 0;
  border: 0;
  border-radius: var(--ds-radius-ctl);
  background: none;
  color: var(--ds-text);
  font: inherit;
  font-weight: 600;
  text-decoration: underline;
  text-underline-offset: 3px;
  cursor: pointer;
}
</style>
