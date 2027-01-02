import { mount } from "@vue/test-utils";
import { afterEach, describe, expect, test, vi } from "vitest";
import BarCocktailList from "./BarCocktailList.vue";
import type { BarCocktailOut, CocktailStatus } from "~/lib/api/types/household";

vi.mock("~/composables/api", () => ({
  useStaticRoutes: () => ({ cocktailSmallImage: (id: string, version: string) => `/img/${id}?${version}` }),
}));

const stubs = {
  "v-icon": { template: "<i />" },
  "NuxtLink": { props: ["to"], template: "<a :href=\"to\"><slot /></a>" },
};

function cocktail(name: string, status: CocktailStatus, missing: string[] = [], image: string | null = null): BarCocktailOut {
  return {
    id: name.toLowerCase(), groupId: "g", householdId: "h", name, status, missing, image,
    ingredients: [{ name: "gin", available: true }, { name: "Campari", available: true }, { name: "orange", optional: true, available: false }],
  };
}

const negroni = cocktail("Negroni", "ready", [], "v1");
const manhattan = cocktail("Manhattan", "almost", ["rye whiskey"]);
const mojito = cocktail("Mojito", "missing", ["rum", "mint"]);

function render(cocktails: BarCocktailOut[], query = "") {
  return mount(BarCocktailList, { props: { cocktails, query }, global: { stubs }, attachTo: document.body });
}
const headings = (wrapper: ReturnType<typeof render>) => wrapper.findAll("h2").map(h => h.text().replace(/\s*\d+$/, ""));

afterEach(() => {
  document.body.innerHTML = "";
});

describe("BarCocktailList", () => {
  test("groups cocktails by what can be made, with what is missing", () => {
    const wrapper = render([mojito, manhattan, negroni]);

    expect(headings(wrapper)).toEqual(["You can make now", "Missing one thing", "Other cocktails"]);
    const links = wrapper.findAll("a");
    expect(links.map(l => l.attributes("href"))).toEqual(["/household/bar/negroni", "/household/bar/manhattan"]);
    expect(links[0]!.text()).toContain("gin, Campari");
    expect(links[0]!.text()).not.toContain("orange");
    expect(links[0]!.find("img").attributes("src")).toBe("/img/negroni?v1");
    expect(links[1]!.text()).toContain("Needs rye whiskey");
    expect(links[1]!.find("img").exists()).toBe(false);
  });

  test("leaves empty groups out", () => {
    expect(headings(render([manhattan]))).toEqual(["Missing one thing"]);
  });

  test("other cocktails start folded and open by hand", async () => {
    const wrapper = render([mojito]);

    expect(wrapper.text()).not.toContain("Mojito");
    await wrapper.find("button[aria-expanded=false]").trigger("click");
    expect(wrapper.text()).toContain("Needs rum, mint");
  });

  test("a search opens other cocktails while it matches one", async () => {
    const wrapper = render([mojito, negroni], "moj");

    expect(wrapper.text()).toContain("Mojito");
    expect(wrapper.text()).not.toContain("Negroni");
    await wrapper.setProps({ query: "" });
    expect(wrapper.text()).not.toContain("Mojito");
  });

  test("a search without a match says so", () => {
    expect(render([negroni], "zzz").text()).toContain("No cocktail matches “zzz”.");
  });
});
