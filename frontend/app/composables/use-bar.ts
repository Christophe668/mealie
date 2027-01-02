import { format } from "date-fns";
import { useUserApi } from "~/composables/api";
import { alert, alertUnreportedError } from "~/composables/use-toast";
import type {
  BarBottleCreate,
  BarBottleOut,
  BarBottleUpdate,
  BarCocktailCreate,
  BarCocktailOut,
  BottleLevel,
} from "~/lib/api/types/household";
import type { RequestResponse } from "~/lib/api/types/non-generated";

/** A new photo, `null` to take the photo away, `undefined` to leave it as it is. */
export type PhotoChange = File | null | undefined;

export type ImportResult
  = | { cocktail: BarCocktailOut; alreadyThere: boolean }
    | { error: string };

/** The writable fields of a bottle, as the full-replace PUT expects them. */
function toBottleUpdate(bottle: BarBottleOut, changes: Partial<BarBottleUpdate> = {}): BarBottleUpdate {
  return {
    name: bottle.name,
    kind: bottle.kind,
    level: bottle.level,
    openedOn: bottle.openedOn ?? null,
    note: bottle.note ?? null,
    ...changes,
  };
}

/**
 * The household's bottles and cocktails, and the changes made to them.
 *
 * Every load is stamped; a response that is no longer the latest one is dropped, so a slow load that
 * started before a change can never put the old bar back on screen. Both lists always load together: which
 * cocktails can be made depends on the bottles.
 */
export function useBar() {
  const api = useUserApi();
  const i18n = useI18n();

  const bottles = ref<BarBottleOut[]>([]);
  const cocktails = ref<BarCocktailOut[]>([]);
  const loading = ref(true);
  const failed = ref(false);
  let seq = 0;

  async function refresh() {
    const stamp = ++seq;
    loading.value = true;
    const [bottleList, cocktailList] = await Promise.all([api.householdBar.getBottles(), api.householdBar.getCocktails()]);
    if (stamp !== seq) {
      return;
    }
    failed.value = !bottleList.data || !cocktailList.data;
    bottles.value = bottleList.data ?? bottles.value;
    cocktails.value = cocktailList.data ?? cocktails.value;
    loading.value = false;
  }

  /**
   * Runs a change, says so if it failed (unless the API interceptor already showed Mealie's own message),
   * and reloads either way so the screen shows what is saved. Gives the saved data, or null.
   */
  async function save<T>(request: Promise<RequestResponse<T>>): Promise<T | null> {
    const { data, error } = await request;
    if (error) {
      alertUnreportedError(error, i18n.t("bar.save-failed"));
    }
    await refresh();
    return error ? null : data;
  }

  const addBottle = (data: BarBottleCreate) => save(api.householdBar.createBottle(data));

  function updateBottle(id: string, changes: Partial<BarBottleUpdate>) {
    const current = bottles.value.find(bottle => bottle.id === id);
    return current ? save(api.householdBar.updateBottle(id, toBottleUpdate(current, changes))) : Promise.resolve(null);
  }

  /** Adds or changes a cocktail with its photo. Once the cocktail is saved this succeeds even when the photo
   * fails, so that trying again can't add it twice. */
  async function saveCocktail(id: string | null, data: BarCocktailCreate, photo: PhotoChange) {
    const request = id ? api.householdBar.updateCocktail(id, data) : api.householdBar.createCocktail(data);
    const { data: saved, error } = await request;
    if (!saved) {
      alertUnreportedError(error, i18n.t("bar.save-failed"));
      return null;
    }
    if (photo !== undefined) {
      const { error: photoError } = photo
        ? await api.householdBar.uploadCocktailImage(saved.id, photo)
        : await api.householdBar.deleteCocktailImage(saved.id);
      if (photoError) {
        alert.error(i18n.t("bar.photo-failed"));
      }
    }
    await refresh();
    return saved;
  }

  async function importCocktail(url: string): Promise<ImportResult> {
    const { data, error, response } = await api.householdBar.importCocktail(url);
    if (!data) {
      const message = error?.response?.data?.detail?.message;
      return { error: typeof message === "string" && message ? message : i18n.t("bar.import-failed") };
    }
    await refresh();
    return { cocktail: data, alreadyThere: response?.status === 200 };
  }

  refresh();

  return {
    bottles,
    cocktails,
    loading,
    failed,
    refresh,
    addBottle,
    updateBottle,
    removeBottle: (id: string) => save(api.householdBar.deleteBottle(id)),
    /** Puts a removed bottle back, from the undo after Remove. */
    restoreBottle: (bottle: BarBottleOut) => addBottle(toBottleUpdate(bottle)),
    setLevel: (id: string, level: BottleLevel) => updateBottle(id, { level }),
    markOpened: (id: string) => updateBottle(id, { openedOn: format(new Date(), "yyyy-MM-dd") }),
    createCocktail: (data: BarCocktailCreate, photo?: PhotoChange) => saveCocktail(null, data, photo),
    updateCocktail: saveCocktail as (id: string, data: BarCocktailCreate, photo?: PhotoChange) => Promise<BarCocktailOut | null>,
    removeCocktail: (id: string) => save(api.householdBar.deleteCocktail(id)),
    importCocktail,
  };
}
