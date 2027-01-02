import { useLocalStorage } from "@vueuse/core";
import { afterEach, describe, expect, test, vi } from "vitest";
import { computed, nextTick, ref } from "vue";
import { clearRecipeExplorerSearchState, useRecipeExplorerSearch } from "./use-recipe-explorer-search";

vi.mock("~/composables/use-logged-in-state", () => ({ useLoggedInState: () => ({ isOwnGroup: ref(true) }) }));
vi.mock("~/composables/store", () => {
  const store = () => ({ store: ref([]) });
  return Object.fromEntries(["Category", "Tag", "Tool", "Food", "Household"]
    .flatMap(k => [[`use${k}Store`, store], [`usePublic${k}Store`, store]]));
});
// The real storage, because what is written there is the point.
vi.mock("~/composables/use-users/preferences", () => ({
  useUserSearchQuerySession: () => ref({ recipe: "" }),
  useUserSortPreferences: () => useLocalStorage("sort-test", { orderBy: "created_at", orderDirection: "desc" }),
}));

afterEach(() => {
  clearRecipeExplorerSearchState("home");
  vi.unstubAllGlobals();
});

describe("recipe search", () => {
  test("a sort and its direction are both remembered for the next visit", async () => {
    const values = new Map<string, string>();
    vi.stubGlobal("localStorage", {
      getItem: (k: string) => values.get(k) ?? null,
      setItem: (k: string, v: string) => values.set(k, v),
      removeItem: (k: string) => values.delete(k),
    });
    Object.defineProperty(window, "localStorage", { value: localStorage, configurable: true });
    vi.stubGlobal("useRoute", () => ({ query: {} }));
    vi.stubGlobal("useRouter", () => ({ push: vi.fn(), replace: vi.fn() }));

    const { setOrderBy, state } = useRecipeExplorerSearch(computed(() => "home"));
    await nextTick();
    setOrderBy("name", "asc");
    await nextTick();
    await nextTick();

    expect(state.value).toMatchObject({ orderBy: "name", orderDirection: "asc" });
    expect(JSON.parse(values.get("sort-test")!)).toEqual({ orderBy: "name", orderDirection: "asc" });
  });
});
