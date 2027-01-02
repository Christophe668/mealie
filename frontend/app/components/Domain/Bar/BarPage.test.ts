import { flushPromises, mount } from "@vue/test-utils";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import { reactive, ref } from "vue";
import type { BarBottleOut, BarCocktailOut } from "~/lib/api/types/household";

// The page wires the bar composable to the Bar components; the composable is a stand-in here.
const bar = vi.hoisted(() => ({ current: null as any }));
vi.mock("~/composables/use-bar", () => ({ useBar: () => bar.current }));
vi.mock("~/composables/api", () => ({ useStaticRoutes: () => ({ cocktailSmallImage: () => "", bottleSmallImage: () => "" }) }));
vi.mock("~/composables/use-toast", () => ({ alert: { info: vi.fn(), error: vi.fn(), success: vi.fn() } }));

vi.mock("vuetify", () => ({ useDisplay: () => ({ mobile: ref(false) }) }));
vi.mock("vuetify/components", () => {
  const dialog = { props: ["modelValue"], template: "<div v-if=\"modelValue\"><slot /></div>" };
  return { VDialog: dialog, VBottomSheet: dialog };
});

const gin: BarBottleOut = { id: "gin", groupId: "g", householdId: "h", name: "Tanqueray", kind: "gin", level: "full" };
const negroni = {
  id: "n", groupId: "g", householdId: "h", name: "Negroni", status: "ready", missing: [], ingredients: [{ name: "gin", available: true }],
} as BarCocktailOut;
const route = reactive({ path: "/household/bar", params: {}, query: {} as Record<string, string> });
const push = vi.fn();
const replace = vi.fn();

function fakeBar() {
  return {
    bottles: ref([gin]),
    cocktails: ref([]),
    loading: ref(false),
    failed: ref(false),
    refresh: vi.fn(),
    addBottle: vi.fn().mockResolvedValue(gin),
    updateBottle: vi.fn().mockResolvedValue(gin),
    removeBottle: vi.fn().mockResolvedValue(gin),
    restoreBottle: vi.fn().mockResolvedValue(gin),
    setLevel: vi.fn(),
    markOpened: vi.fn(),
    createCocktail: vi.fn(),
    importCocktail: vi.fn(),
  };
}

async function render() {
  const { default: BarPage } = await import("~/pages/household/bar/index.vue");
  return mount(BarPage, {
    global: {
      stubs: {
        "v-dialog": { props: ["modelValue"], template: "<div v-if=\"modelValue\"><slot /></div>" },
        "v-icon": { template: "<i />" },
        "NuxtLink": { props: ["to"], template: "<a :href=\"to\"><slot /></a>" },
      },
    },
    attachTo: document.body,
  });
}

beforeEach(() => {
  bar.current = fakeBar();
  route.query = { tab: "bottles" };
  vi.clearAllMocks();
  vi.stubGlobal("definePageMeta", () => {});
  vi.stubGlobal("useSeoMeta", () => {});
  vi.stubGlobal("useRoute", () => route);
  vi.stubGlobal("useRouter", () => ({ push, replace }));
  vi.stubGlobal("useState", (_key: string, init: () => unknown) => ref(init()));
});

afterEach(() => {
  vi.unstubAllGlobals();
  document.body.innerHTML = "";
});

describe("bar page: bottles", () => {
  test("the tab comes from the URL, Cocktails by default", async () => {
    const wrapper = await render();
    const current = () => wrapper.find(".bar-page__tab[aria-current]").text();

    expect(current()).toBe("Bottles");
    expect(wrapper.text()).toContain("Tanqueray");
    route.query = {};
    await flushPromises();
    expect(current()).toBe("Cocktails");
    expect(wrapper.text()).not.toContain("Tanqueray");
  });

  test("Undo after Remove puts the bottle back once, however often it is pressed", async () => {
    const { alert } = await import("~/composables/use-toast");
    const wrapper = await render();

    await wrapper.find("li button").trigger("click");
    await wrapper.findAll("button").find(b => b.text().trim() === "Remove")!.trigger("click");
    await flushPromises();
    expect(bar.current.removeBottle).toHaveBeenCalledWith("gin");

    const [text, , options] = vi.mocked(alert.info).mock.calls.at(-1)!;
    expect(text).toBe("Tanqueray removed");
    options!.action!.onClick();
    options!.action!.onClick();
    expect(bar.current.restoreBottle).toHaveBeenCalledExactlyOnceWith(gin);
  });

  test("a bottle's sheet follows its saved level", async () => {
    bar.current.setLevel.mockImplementation((id: string, level: string) => {
      bar.current.bottles.value = [{ ...gin, id, level }];
    });
    const wrapper = await render();
    await wrapper.find("li button").trigger("click");

    const low = () => wrapper.findAll("[aria-pressed]").find(b => b.text() === "Low")!;
    await low().trigger("click");
    expect(bar.current.setLevel).toHaveBeenCalledWith("gin", "low");
    expect(low().attributes("aria-pressed")).toBe("true");
  });

  test("?add=1 opens the form for a new bottle", async () => {
    route.query = { tab: "bottles", add: "1" };
    const wrapper = await render();

    expect(wrapper.find("form h2").text()).toBe("Add a bottle");
    expect(replace).toHaveBeenCalledWith({ query: { tab: "bottles", add: undefined } });
  });

  test("an empty bar offers to add the first bottle", async () => {
    bar.current.bottles.value = [];
    const wrapper = await render();

    expect(wrapper.text()).toContain("Add your first bottle");
    await wrapper.findAll("button").find(b => b.text() === "Add a bottle")!.trigger("click");
    expect(wrapper.find("form").exists()).toBe(true);
  });

  test("a failed load says so and is not an empty bar", async () => {
    bar.current.bottles.value = [];
    bar.current.failed.value = true;
    const wrapper = await render();

    expect(wrapper.find("[role=alert]").text()).toContain("Couldn’t load the bar.");
    expect(wrapper.text()).not.toContain("Add your first bottle");
  });
});

describe("bar page: cocktails", () => {
  beforeEach(() => {
    route.query = {};
  });

  test("an empty list offers both ways to add, and so does Add", async () => {
    const wrapper = await render();

    expect(wrapper.text()).toContain("Add your first cocktail");
    await wrapper.findAll("button").find(b => b.text() === "Write it myself")!.trigger("click");
    expect(wrapper.find("form h2").text()).toBe("New cocktail");

    bar.current.cocktails.value = [negroni];
    await flushPromises();
    await wrapper.find("button[aria-haspopup=menu]").trigger("click");
    expect(wrapper.findAll("[role=menuitem]").map(i => i.text())).toEqual(["From a link", "Write it myself"]);
  });

  test("an import opens the cocktail, and says when it was already there", async () => {
    const { alert } = await import("~/composables/use-toast");
    bar.current.importCocktail.mockResolvedValue({ cocktail: negroni, alreadyThere: true });
    const wrapper = await render();

    await wrapper.findAll("button").find(b => b.text() === "From a link")!.trigger("click");
    await wrapper.find("form input").setValue("https://example.com/negroni");
    await wrapper.find("form").trigger("submit");
    await flushPromises();

    expect(push).toHaveBeenCalledWith("/household/bar/n");
    expect(vi.mocked(alert.info)).toHaveBeenCalledWith("Negroni was already in your bar");
  });
});
