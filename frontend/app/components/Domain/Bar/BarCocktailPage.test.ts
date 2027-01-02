import { flushPromises, mount } from "@vue/test-utils";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import { ref } from "vue";
import type { BarCocktailOut } from "~/lib/api/types/household";

const bar = vi.hoisted(() => ({ current: null as any }));
const push = vi.hoisted(() => vi.fn());
vi.mock("~/composables/use-bar", () => ({ useBar: () => bar.current }));
vi.mock("~/composables/use-toast", () => ({ alert: { info: vi.fn(), error: vi.fn() } }));
vi.mock("~/composables/api", () => ({ useStaticRoutes: () => ({ cocktailImage: () => "/negroni.webp" }) }));

const negroni: BarCocktailOut = {
  id: "n", groupId: "g", householdId: "h", name: "Negroni", status: "almost", missing: ["Campari"], image: "v1", glass: "tumbler",
  instructions: "Stir <b>well</b>.\n\nServe.", note: "Christmas", sourceUrl: "https://www.example.com/negroni",
  ingredients: [
    { name: "gin", quantity: 3, unit: "cl", available: true },
    { name: "Campari", quantity: 3, unit: "cl", available: false },
  ],
};

async function render() {
  const { default: Page } = await import("~/pages/household/bar/[id].vue");
  return mount(Page, {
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
  vi.clearAllMocks();
  bar.current = {
    cocktails: ref([negroni]), loading: ref(false), failed: ref(false), refresh: vi.fn(),
    updateCocktail: vi.fn(), removeCocktail: vi.fn().mockResolvedValue(negroni),
  };
  vi.stubGlobal("definePageMeta", () => {});
  vi.stubGlobal("useSeoMeta", () => {});
  vi.stubGlobal("useRoute", () => ({ path: "/household/bar/n", params: { id: "n" }, query: {} }));
  vi.stubGlobal("useRouter", () => ({ push }));
  vi.stubGlobal("useState", (_key: string, init: () => unknown) => ref(init()));
});

afterEach(() => {
  vi.unstubAllGlobals();
  document.body.innerHTML = "";
});

describe("cocktail page", () => {
  test("shows the recipe, with what is at home and what is missing in words", async () => {
    const wrapper = await render();

    const ingredients = wrapper.findAll(".cocktail__ingredient").map(i => i.text().replace(/\s+/g, " "));
    expect(ingredients).toEqual(["3 cl gin At home", "3 cl Campari Missing"]);
    // plain text, never HTML
    expect(wrapper.findAll("ol li").map(li => li.text())).toEqual(["Stir <b>well</b>.", "Serve."]);
    expect(wrapper.find("img").attributes("src")).toBe("/negroni.webp");
    const source = wrapper.find("a[target=_blank]");
    expect(source.text()).toBe("Source: example.com");
    expect(source.attributes("rel")).toBe("noopener noreferrer");
  });

  test("deletes only once confirmed, then goes back to the bar", async () => {
    const wrapper = await render();

    await wrapper.findAll("button").find(b => b.text() === "Delete")!.trigger("click");
    expect(bar.current.removeCocktail).not.toHaveBeenCalled();
    expect(wrapper.text()).toContain("Delete Negroni?");
    await wrapper.find("form").trigger("submit");
    await flushPromises();

    expect(bar.current.removeCocktail).toHaveBeenCalledExactlyOnceWith("n");
    expect(push).toHaveBeenCalledWith("/household/bar");
  });

  test("says when the cocktail no longer exists, but not when the bar failed to load", async () => {
    bar.current.cocktails.value = [];
    const wrapper = await render();
    expect(wrapper.text()).toContain("This cocktail no longer exists");

    bar.current.failed.value = true;
    await flushPromises();
    expect(wrapper.text()).not.toContain("no longer exists");
    expect(wrapper.find("[role=alert]").text()).toContain("Couldn’t load the bar.");
  });
});
