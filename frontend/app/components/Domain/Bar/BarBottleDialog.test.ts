import { flushPromises, mount } from "@vue/test-utils";
import { afterEach, describe, expect, test, vi } from "vitest";
import BarBottleDialog from "./BarBottleDialog.vue";
import type { PhotoChange } from "~/composables/use-bar";
import type { BarBottleCreate, BarBottleOut } from "~/lib/api/types/household";

vi.mock("~/composables/api", () => ({ useStaticRoutes: () => ({ bottleSmallImage: (id: string, version: string) => `/${id}?${version}` }) }));

// jsdom's files aren't the ones Node's createObjectURL takes
vi.spyOn(URL, "createObjectURL").mockReturnValue("blob:chosen");
vi.spyOn(URL, "revokeObjectURL").mockReturnValue();

const stubs = { "v-dialog": { template: "<div><slot /></div>" }, "v-icon": { template: "<i />" } };
const gin: BarBottleOut = {
  id: "gin", groupId: "g", householdId: "h", name: "Tanqueray", kind: "gin", level: "low", openedOn: "2026-10-21", note: "Top shelf",
};

function render(save: (data: BarBottleCreate, photo: PhotoChange) => Promise<boolean>, bottle: BarBottleOut | null = null) {
  return mount(BarBottleDialog, {
    props: { "bottle": bottle, "kinds": ["mirabelle"], "save": save, "modelValue": true, "onUpdate:modelValue": vi.fn() },
    global: { stubs },
    attachTo: document.body,
  });
}

function field(wrapper: ReturnType<typeof render>, label: string) {
  return wrapper.findAll("label").find(l => l.text().startsWith(label))!.find("input, select, textarea");
}

afterEach(() => {
  document.body.innerHTML = "";
});

describe("BarBottleDialog", () => {
  test("needs a name and a kind", async () => {
    const save = vi.fn().mockResolvedValue(true);
    const wrapper = render(save);

    await field(wrapper, "Name on the label").setValue("Tanqueray");
    await field(wrapper, "Kind").setValue("   ");
    await wrapper.find("form").trigger("submit");
    expect(save).not.toHaveBeenCalled();

    await field(wrapper, "Name on the label").setValue(" ");
    await field(wrapper, "Kind").setValue("gin");
    await wrapper.find("form").trigger("submit");
    expect(save).not.toHaveBeenCalled();
  });

  test("suggests kinds and takes any other text", async () => {
    const save = vi.fn().mockResolvedValue(true);
    const wrapper = render(save);

    const suggested = wrapper.findAll("datalist option").map(o => o.attributes("value"));
    expect(suggested).toContain("gin");
    expect(suggested).toContain("mirabelle");

    await field(wrapper, "Name on the label").setValue(" Chartreuse verte ");
    await field(wrapper, "Kind").setValue("herbal liqueur");
    await wrapper.find("form").trigger("submit");
    await flushPromises();

    expect(save).toHaveBeenCalledExactlyOnceWith({
      name: "Chartreuse verte", kind: "herbal liqueur", level: "full", openedOn: null, note: null,
    }, undefined);
    expect(wrapper.emitted("update:modelValue")).toEqual([[false]]);
  });

  test("starts from the bottle, and a failed save keeps the dialog and its text", async () => {
    const save = vi.fn().mockResolvedValue(false);
    const wrapper = render(save, gin);

    await field(wrapper, "Name on the label").setValue("Tanqueray Ten");
    await wrapper.find("form").trigger("submit");
    await flushPromises();

    expect(save).toHaveBeenCalledWith({
      name: "Tanqueray Ten", kind: "gin", level: "low", openedOn: "2026-10-21", note: "Top shelf",
    }, undefined);
    expect(wrapper.emitted("update:modelValue")).toBeUndefined();
    expect((field(wrapper, "Name on the label").element as HTMLInputElement).value).toBe("Tanqueray Ten");
  });

  test("shows the photo, and sends a new one or that it goes away", async () => {
    const save = vi.fn().mockResolvedValue(false);
    const wrapper = render(save, { ...gin, image: "v1" });
    const submit = async () => {
      await wrapper.find("form").trigger("submit");
      await flushPromises();
      return save.mock.calls.at(-1)![1];
    };
    expect(wrapper.find("img").attributes("src")).toBe("/gin?v1");

    await wrapper.findAll("button").find(b => b.text() === "Remove the photo")!.trigger("click");
    expect(wrapper.find("img").exists()).toBe(false);
    expect(await submit()).toBeNull();

    const photo = new File(["x"], "gin.jpg", { type: "image/jpeg" });
    const input = wrapper.find("input[type=file]");
    Object.defineProperty(input.element, "files", { value: [photo] });
    await input.trigger("change");
    expect(wrapper.find("img").attributes("src")).toMatch(/^blob:/);
    expect(await submit()).toBe(photo);
  });
});
