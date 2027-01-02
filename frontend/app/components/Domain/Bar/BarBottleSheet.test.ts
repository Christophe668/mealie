import { flushPromises, mount } from "@vue/test-utils";
import { afterEach, describe, expect, test, vi } from "vitest";
import { ref } from "vue";
import BarBottleSheet from "./BarBottleSheet.vue";
import type { BarBottleOut } from "~/lib/api/types/household";

vi.mock("~/composables/api", () => ({ useStaticRoutes: () => ({ bottleSmallImage: () => "/photo" }) }));
vi.mock("vuetify", () => ({ useDisplay: () => ({ mobile: ref(true) }) }));
vi.mock("vuetify/components", () => {
  const dialog = { props: ["modelValue"], template: "<div v-if=\"modelValue\"><slot /></div>" };
  return { VDialog: dialog, VBottomSheet: dialog };
});

const gin: BarBottleOut = {
  id: "gin", groupId: "g", householdId: "h", name: "Tanqueray", kind: "gin", level: "full", openedOn: "2026-10-21", note: "Second bottle",
};

function render(bottle: BarBottleOut | null = gin) {
  return mount(BarBottleSheet, {
    props: { modelValue: true, bottle, today: new Date(2026, 9, 24) },
    global: { stubs: { "v-icon": { template: "<i />" } } },
    attachTo: document.body,
  });
}

afterEach(() => {
  document.body.innerHTML = "";
});

describe("BarBottleSheet", () => {
  test("says what the bottle is, when it was opened and its note", () => {
    const text = render().text();

    for (const part of ["Tanqueray", "gin", "Opened 3 days ago", "Second bottle"]) {
      expect(text).toContain(part);
    }
  });

  test("one tap sets the level, and the sheet stays open to show it", async () => {
    const wrapper = render();
    const levels = wrapper.findAll("[aria-pressed]");
    expect(levels.map(l => [l.text(), l.attributes("aria-pressed")])).toEqual([["Full", "true"], ["Low", "false"], ["Finished", "false"]]);

    await levels[1]!.trigger("click");
    expect(wrapper.emitted("level")).toEqual([[gin, "low"]]);
    expect(wrapper.emitted("update:modelValue")).toBeUndefined();

    await levels[0]!.trigger("click");
    expect(wrapper.emitted("level")).toHaveLength(1);
  });

  test.each([["Opened today", "opened", false], ["Edit", "edit", true], ["Remove", "remove", true]])("%s", async (label, event, closes) => {
    const wrapper = render();

    await wrapper.findAll("button").find(b => b.text() === label)!.trigger("click");
    await flushPromises();
    expect(wrapper.emitted(event)).toEqual([[gin]]);
    expect(!!wrapper.emitted("update:modelValue")).toBe(closes);
  });
});
