import { mount } from "@vue/test-utils";
import { afterEach, describe, expect, test, vi } from "vitest";
import BarBottleList from "./BarBottleList.vue";
import type { BarBottleOut } from "~/lib/api/types/household";

vi.mock("~/composables/api", () => ({ useStaticRoutes: () => ({ bottleSmallImage: (id: string, version: string) => `/${id}?${version}` }) }));

const base = { groupId: "g", householdId: "h" };
const gin: BarBottleOut = { ...base, id: "gin", name: "Tanqueray", kind: "gin", level: "full" };
const campari: BarBottleOut = { ...base, id: "campari", name: "Campari", kind: "campari", level: "low" };
const rum: BarBottleOut = { ...base, id: "rum", name: "Havana Club 3", kind: "rum", level: "out" };

function render(bottles = [gin, campari, rum]) {
  return mount(BarBottleList, {
    props: { bottles },
    global: { stubs: { "v-icon": { template: "<i class=\"v-icon\" aria-hidden=\"true\" />" } } },
    attachTo: document.body,
  });
}
const tiles = (wrapper: ReturnType<typeof render>) => wrapper.findAll("li button").map(b => b.text());
const chip = (wrapper: ReturnType<typeof render>, label: string) => wrapper.findAll("[aria-pressed]").find(c => c.text().startsWith(label))!;

afterEach(() => {
  document.body.innerHTML = "";
});

describe("BarBottleList", () => {
  test("shows bottles under their family, and only the level worth knowing", () => {
    const wrapper = render();

    expect(wrapper.findAll("h2").map(h => h.text())).toEqual(["Gin", "Wines and aperitifs", "Finished 1"]);
    expect(tiles(wrapper)).toEqual(["Tanqueray", "CampariLow"]);
  });

  test("shows the bottle's photo, or a bottle icon when there is none", () => {
    const wrapper = render([{ ...gin, image: "v1" }, { ...gin, id: "other", name: "Zuidam" }]);
    const [withPhoto, without] = wrapper.findAll("li button");

    expect(withPhoto!.find("img").attributes("src")).toBe("/gin?v1");
    expect(without!.find("img").exists()).toBe(false);
    expect(without!.find(".v-icon").exists()).toBe(true);
  });

  test("tapping a bottle opens it", async () => {
    const wrapper = render();

    await wrapper.find("li button").trigger("click");
    expect(wrapper.emitted("open")).toEqual([[gin]]);
  });

  test("chips narrow the list to a family or to what runs low", async () => {
    const wrapper = render();
    expect(wrapper.findAll("[aria-pressed]").map(c => c.text())).toEqual(["All 2", "Running low 1", "Gin 1", "Wines and aperitifs 1"]);

    await chip(wrapper, "Gin").trigger("click");
    expect(tiles(wrapper)).toEqual(["Tanqueray"]);
    await chip(wrapper, "Running low").trigger("click");
    expect(tiles(wrapper)).toEqual(["CampariLow"]);

    // The last low bottle was refilled: its chip goes, and everything is back.
    await wrapper.setProps({ bottles: [gin, { ...campari, level: "full" }] });
    expect(tiles(wrapper)).toEqual(["Tanqueray", "Campari"]);
  });

  test("a search looks everywhere, finished bottles included, and says when nothing matches", async () => {
    const wrapper = render();
    await chip(wrapper, "Gin").trigger("click");

    await wrapper.find("input[type=search]").setValue("havana");
    expect(tiles(wrapper)).toEqual(["Havana Club 3"]);

    await wrapper.find("input[type=search]").setValue("zzz");
    expect(wrapper.text()).toContain("No bottle matches.");
  });
});
