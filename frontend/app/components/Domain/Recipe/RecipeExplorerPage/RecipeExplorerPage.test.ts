import { flushPromises, mount } from "@vue/test-utils";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import { computed, ref } from "vue";

// The page wires the search state to the toolbar, the filter sheet and the tiles; search and stores are stand-ins.
const mocks = vi.hoisted(() => ({ search: null as any, own: true, stores: {} as Record<string, any>, random: null as any }));
vi.mock("~/composables/use-recipe-explorer-search", () => ({
  useRecipeExplorerSearch: () => mocks.search,
  clearRecipeExplorerSearchState: vi.fn(),
}));
vi.mock("~/composables/use-logged-in-state", () => ({ useLoggedInState: () => ({ isOwnGroup: ref(mocks.own) }) }));
vi.mock("~/composables/recipes", () => ({
  useLazyRecipes: () => ({ recipes: ref(mocks.stores.recipes), appendRecipes: vi.fn(), replaceRecipes: vi.fn() }),
}));
vi.mock("~/composables/store", () => {
  const store = (key: string) => () => ({ store: ref(mocks.stores[key]) });
  return Object.fromEntries(["Category", "Tag", "Tool", "Food", "Household"]
    .flatMap(k => [[`use${k}Store`, store(k)], [`usePublic${k}Store`, store(k)]]));
});
vi.mock("~/composables/api", () => ({ useStaticRoutes: () => ({ recipeSmallImage: (id: string) => `/img/${id}` }) }));
vi.mock("~/composables/use-focus-return", () => ({ useFocusReturn: () => {} }));
vi.mock("vuetify", () => ({ useDisplay: () => ({ mobile: ref(false) }) }));
vi.mock("vuetify/components", () => {
  const dialog = { props: ["modelValue"], template: "<div v-if=\"modelValue\"><slot /></div>" };
  return { VDialog: dialog, VBottomSheet: dialog };
});
vi.mock("~/components/Domain/Recipe/RecipeCardSection.vue", () => ({
  default: {
    template: "<div><slot name=\"cards\" /></div>",
    setup: (_: unknown, { expose }: any) => expose({ navigateRandom: mocks.random }),
  },
}));
vi.mock("~/components/Domain/Recipe/RecipeContextMenu/RecipeContextMenu.vue", () => ({ default: { template: "<i class=\"menu\" />" } }));
vi.mock("~/components/Domain/Recipe/RecipeFavoriteBadge.vue", () => ({ default: { template: "<i />" } }));

const dinner = { id: "c1", name: "Dinner" };
const quick = { id: "t1", name: "Quick" };
const family = { id: "t2", name: "Family" };
const curry = { id: "r1", slug: "curry", name: "Curry", image: "v1", totalTime: "30 minutes", rating: 4.5, lastMade: null };

function fakeSearch() {
  const state = ref({
    auto: false, ready: true, search: "", orderBy: "created_at", orderDirection: "desc",
    requireAllCategories: false, requireAllTags: false, requireAllTools: false, requireAllFoods: false, randomSeed: 0,
  });
  return {
    state,
    selectedCategories: ref([]), selectedFoods: ref([]), selectedHouseholds: ref([]), selectedTags: ref([] as any[]), selectedTools: ref([]),
    passedQueryWithSeed: computed(() => ({})),
    search: vi.fn(),
    reset: vi.fn(() => Object.assign(state.value, { search: "", orderBy: "created_at", orderDirection: "desc" })),
    toggleOrderDirection: vi.fn(),
    setOrderBy: vi.fn((orderBy: string, orderDirection: string) => Object.assign(state.value, { orderBy, orderDirection })),
    setRandomOrderBy: vi.fn(),
    initialize: vi.fn().mockResolvedValue(undefined),
  };
}

async function render() {
  const { default: Page } = await import("./RecipeExplorerPage.vue");
  const wrapper = mount(Page, {
    props: { links: [{ key: "timeline", label: "Timeline", icon: "timelineText", to: "/t" }] },
    global: {
      stubs: {
        "v-icon": { template: "<i />" },
        "NuxtLink": { props: ["to"], template: "<a :href=\"to\"><slot /></a>" },
      },
    },
    attachTo: document.body,
  });
  await flushPromises();
  return wrapper;
}

const button = (wrapper: any, text: string) => wrapper.findAll("button").find((b: any) => b.text().includes(text))!;

beforeEach(() => {
  mocks.search = fakeSearch();
  mocks.own = true;
  mocks.random = vi.fn();
  mocks.stores = { recipes: [curry], Category: [dinner], Tag: [quick, family], Tool: [], Food: [], Household: [{ id: "h", name: "Home" }] };
  vi.stubGlobal("useMealieAuth", () => ({ user: ref({ id: "u", groupSlug: "home" }) }));
  vi.stubGlobal("useRoute", () => ({ path: "/g/home/recipes", params: { groupSlug: "home" }, query: {} }));
  vi.stubGlobal("useNuxtApp", () => ({ $globals: { icons: {} } }));
});

afterEach(() => {
  vi.unstubAllGlobals();
  document.body.innerHTML = "";
});

describe("recipes page", () => {
  test("shows each recipe with its photo and time, linked to the recipe", async () => {
    const wrapper = await render();
    const link = wrapper.find(".recipe-tile a");

    expect(link.attributes("href")).toBe("/g/home/r/curry");
    expect(link.find("img").attributes("src")).toBe("/img/r1");
    expect(link.text()).toContain("30 minutes");
  });

  test("a tile shows what the list is sorted by", async () => {
    const wrapper = await render();
    mocks.search.state.value.orderBy = "rating";
    await flushPromises();
    expect(wrapper.find(".recipe-tile__fact").text()).toBe("★ 4.5");

    mocks.search.state.value.orderBy = "last_made";
    await flushPromises();
    expect(wrapper.find(".recipe-tile__fact").text()).toBe("Never cooked");
  });

  test("always searches as you type, even when an old session turned it off", async () => {
    await render();
    expect(mocks.search.state.value.auto).toBe(true);
  });

  test("the filter sheet offers only what there is to choose from, and a choice becomes a removable chip", async () => {
    const wrapper = await render();
    await button(wrapper, "Filter").trigger("click");
    expect(wrapper.findAll(".filter-sheet__facet").map(f => f.text())).toEqual(["Categories", "Tags"]);

    await button(wrapper, "Tags").trigger("click");
    await wrapper.findAll(".filter-sheet__option input")[0]!.trigger("change");
    expect(mocks.search.selectedTags.value).toEqual([quick]);
    expect(wrapper.find(".filter-sheet__all").exists()).toBe(false);

    await wrapper.findAll(".filter-sheet__option input")[1]!.trigger("change");
    await wrapper.find(".filter-sheet__all input").trigger("change");
    expect(mocks.search.state.value.requireAllTags).toBe(true);

    await wrapper.find("button[aria-label='Remove filter Quick']").trigger("click");
    expect(mocks.search.selectedTags.value).toEqual([family]);
  });

  test("clearing the filters keeps the search text and the sort", async () => {
    mocks.search.selectedTags.value = [quick];
    Object.assign(mocks.search.state.value, { search: "curry", orderBy: "name", requireAllTags: true });
    const wrapper = await render();
    await wrapper.find(".explorer__clear").trigger("click");

    expect(mocks.search.selectedTags.value).toEqual([]);
    expect(mocks.search.state.value).toMatchObject({ search: "curry", orderBy: "name", requireAllTags: false });
  });

  test("no result offers to clear the search, which keeps the sort", async () => {
    mocks.stores.recipes = [];
    Object.assign(mocks.search.state.value, { search: "zzz", orderBy: "name", orderDirection: "asc" });
    const wrapper = await render();
    await button(wrapper, "Clear search and filters").trigger("click");

    expect(mocks.search.state.value).toMatchObject({ search: "", orderBy: "name", orderDirection: "asc" });
  });

  test("choosing a sort starts it in its usual direction", async () => {
    const wrapper = await render();
    await button(wrapper, "Newest").trigger("click");
    await button(wrapper, "Name").trigger("click");

    expect(mocks.search.state.value).toMatchObject({ orderBy: "name", orderDirection: "asc" });
  });

  test("the dice opens a random recipe", async () => {
    const wrapper = await render();
    await wrapper.find(".explorer__random").trigger("click");
    expect(mocks.random).toHaveBeenCalled();
  });

  test("the search shortcut focuses this page's field", async () => {
    const wrapper = await render();
    window.dispatchEvent(new KeyboardEvent("keydown", { key: "k", metaKey: true }));
    expect(document.activeElement).toBe(wrapper.find("input[type=search]").element);
  });

  test("visitors get neither card menus nor the last-cooked sort", async () => {
    mocks.own = false;
    const wrapper = await render();
    expect(wrapper.find(".menu").exists()).toBe(false);
    await button(wrapper, "Newest").trigger("click");
    expect(button(wrapper, "Last cooked")).toBeUndefined();
  });
});
