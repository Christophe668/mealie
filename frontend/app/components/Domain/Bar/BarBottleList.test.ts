import { mount } from "@vue/test-utils";
import { afterEach, describe, expect, test, vi } from "vitest";
import BarBottleList from "./BarBottleList.vue";
import type { BarBottleOut } from "~/lib/api/types/household";

vi.mock("~/composables/api", () => ({ useStaticRoutes: () => ({ bottleSmallImage: (id: string, version: string) => `/${id}?${version}` }) }));

const stubs = { "v-icon": { template: "<i class=\"v-icon\" aria-hidden=\"true\" />" } };
const gin: BarBottleOut = { id: "gin", groupId: "g", householdId: "h", name: "Tanqueray", kind: "gin", level: "full", openedOn: "2026-10-21" };
const rum: BarBottleOut = { id: "rum", groupId: "g", householdId: "h", name: "Havana Club 3", kind: "rum", level: "out" };

function render(bottles = [gin, rum]) {
  return mount(BarBottleList, {
    props: { bottles, today: new Date(2026, 9, 24) },
    global: { stubs },
    attachTo: document.body,
  });
}

afterEach(() => {
  document.body.innerHTML = "";
});

describe("BarBottleList", () => {
  test("lists bottles under their kind with the level and when they were opened", () => {
    const wrapper = render();

    expect(wrapper.findAll("h2").map(h => h.text())).toEqual(["gin", "Finished 1"]);
    const row = wrapper.find("li").text();
    expect(row).toContain("Tanqueray");
    expect(row).toContain("Full");
    expect(row).toContain("Opened 3 days ago");
  });

  test("finished bottles are folded away and say what they are", async () => {
    const wrapper = render();
    const fold = wrapper.find("button[aria-expanded]:not([aria-haspopup])");

    expect(fold.text()).toContain("Finished");
    expect(wrapper.text()).not.toContain("Havana Club 3");
    await fold.trigger("click");
    expect(fold.attributes("aria-expanded")).toBe("true");
    expect(wrapper.text()).toContain("Havana Club 3");
    expect(wrapper.text()).toContain("rum");
  });

  test("shows the bottle's photo, or a bottle icon when there is none", () => {
    const wrapper = render([{ ...gin, image: "v1" }, { ...gin, id: "other", name: "Zuidam" }]);
    const [withPhoto, without] = wrapper.findAll("li .bottle-row__main");

    expect(withPhoto!.find("img").attributes("src")).toBe("/gin?v1");
    expect(without!.find("img").exists()).toBe(false);
    expect(without!.find(".bottle-row__photo .v-icon").exists()).toBe(true);
  });

  test("tapping the row edits the bottle", async () => {
    const wrapper = render();

    await wrapper.find("li button").trigger("click");
    expect(wrapper.emitted("edit")).toEqual([[gin]]);
  });

  test.each([
    ["Full", "level", [gin, "full"]],
    ["Low", "level", [gin, "low"]],
    ["Finished", "level", [gin, "out"]],
    ["Opened today", "opened", [gin]],
    ["Remove", "remove", [gin]],
  ])("the menu button offers %s", async (label, event, payload) => {
    const wrapper = render([gin]);
    const trigger = wrapper.find("button[aria-label='Actions for Tanqueray']");
    expect(trigger.exists()).toBe(true);

    await trigger.trigger("click");
    const entries = wrapper.findAll("[role=menu] button");
    expect(entries.map(e => e.text().trim())).toEqual(["Full", "Low", "Finished", "Opened today", "Remove"]);
    await entries.find(e => e.text().trim() === label)!.trigger("click");

    expect(wrapper.emitted(event)).toEqual([payload]);
  });
});
