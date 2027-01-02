import { flushPromises, mount } from "@vue/test-utils";
import { afterEach, describe, expect, test, vi } from "vitest";
import BarCocktailDialog from "./BarCocktailDialog.vue";
import type { PhotoChange } from "~/composables/use-bar";
import type { BarCocktailCreate, BarCocktailOut } from "~/lib/api/types/household";

vi.mock("~/composables/api", () => ({ useStaticRoutes: () => ({ cocktailSmallImage: () => "/saved" }) }));

// jsdom's files aren't the ones Node's createObjectURL takes
vi.spyOn(URL, "createObjectURL").mockReturnValue("blob:chosen");
vi.spyOn(URL, "revokeObjectURL").mockReturnValue();

const stubs = { "v-dialog": { template: "<div><slot /></div>" }, "v-icon": { template: "<i />" } };
const negroni: BarCocktailOut = {
  id: "n", groupId: "g", householdId: "h", name: "Negroni", status: "ready", missing: [], image: "v1",
  glass: "tumbler", instructions: "Stir.\nServe.", note: null, sourceUrl: "https://example.com/negroni",
  ingredients: [
    { name: "gin", quantity: 3.5, unit: "cl", optional: false, available: true },
    { name: "orange", quantity: null, unit: null, optional: true, available: false },
  ],
};

type Save = (data: BarCocktailCreate, photo: PhotoChange) => Promise<boolean>;

function render(save: Save = vi.fn().mockResolvedValue(true), cocktail: BarCocktailOut | null = null) {
  return mount(BarCocktailDialog, {
    props: { "cocktail": cocktail, "save": save, "modelValue": true, "onUpdate:modelValue": vi.fn() },
    global: { stubs },
    attachTo: document.body,
  });
}
type Wrapper = ReturnType<typeof render>;

const rows = (wrapper: Wrapper) => wrapper.findAll("[role=group]");
const button = (wrapper: Wrapper, label: string) =>
  wrapper.findAll("button").find(b => b.text() === label || b.attributes("aria-label") === label)!;

async function fillRow(wrapper: Wrapper, index: number, amount: string, unit: string, name: string) {
  const [amountInput, unitInput, nameInput] = rows(wrapper)[index]!.findAll("input[type=text]");
  await amountInput!.setValue(amount);
  await unitInput!.setValue(unit);
  await nameInput!.setValue(name);
}

async function submit(wrapper: Wrapper) {
  await wrapper.find("form").trigger("submit");
  await flushPromises();
}

const ingredientNames = (wrapper: Wrapper) =>
  rows(wrapper).map(row => (row.findAll("input[type=text]")[2]!.element as HTMLInputElement).value);

afterEach(() => {
  document.body.innerHTML = "";
});

describe("BarCocktailDialog", () => {
  test("sends a comma amount as a number and drops blank rows", async () => {
    const save = vi.fn().mockResolvedValue(true);
    const wrapper = render(save);

    await wrapper.find("input[name=name]").setValue(" Gimlet ");
    await fillRow(wrapper, 0, "1,5", "cl", "lime juice");
    await button(wrapper, "Add an ingredient").trigger("click");
    await button(wrapper, "Add an ingredient").trigger("click");
    await fillRow(wrapper, 2, "", "", "gin");
    await submit(wrapper);

    expect(save).toHaveBeenCalledExactlyOnceWith({
      name: "Gimlet", glass: null, instructions: null, note: null, sourceUrl: null,
      ingredients: [
        { name: "lime juice", quantity: 1.5, unit: "cl", optional: false },
        { name: "gin", quantity: null, unit: null, optional: false },
      ],
    }, undefined);
    expect(wrapper.emitted("update:modelValue")).toEqual([[false]]);
  });

  test("an unreadable amount shows an error on its field and blocks the save", async () => {
    const save = vi.fn().mockResolvedValue(true);
    const wrapper = render(save);

    await wrapper.find("input[name=name]").setValue("Gimlet");
    await fillRow(wrapper, 0, "abc", "cl", "gin");
    await submit(wrapper);

    const amount = rows(wrapper)[0]!.find("input[type=text]");
    expect(save).not.toHaveBeenCalled();
    expect(amount.attributes("aria-invalid")).toBe("true");
    expect(document.getElementById(amount.attributes("aria-describedby")!)!.textContent).toContain("Write a number");
    expect(document.activeElement).toBe(amount.element);
  });

  test("an amount without an ingredient, and a link that is not one, block the save", async () => {
    const save = vi.fn().mockResolvedValue(true);
    const wrapper = render(save);

    await wrapper.find("input[name=name]").setValue("Gimlet");
    await fillRow(wrapper, 0, "3", "cl", " ");
    await submit(wrapper);
    expect(save).not.toHaveBeenCalled();
    expect(wrapper.text()).toContain("Name this ingredient");

    await fillRow(wrapper, 0, "3", "cl", "gin");
    await wrapper.find("input[name=sourceUrl]").setValue("example.com");
    await submit(wrapper);
    expect(save).not.toHaveBeenCalled();
    expect(wrapper.text()).toContain("Use a link that starts with");
  });

  test("rows can be moved and removed with buttons", async () => {
    const wrapper = render(undefined, negroni);

    expect(ingredientNames(wrapper)).toEqual(["gin", "orange"]);
    await rows(wrapper)[1]!.find("button[aria-label='Move up']").trigger("click");
    expect(ingredientNames(wrapper)).toEqual(["orange", "gin"]);
    await rows(wrapper)[0]!.find("button[aria-label='Move down']").trigger("click");
    expect(ingredientNames(wrapper)).toEqual(["gin", "orange"]);
    await rows(wrapper)[0]!.find("button[aria-label='Remove this ingredient']").trigger("click");
    expect(ingredientNames(wrapper)).toEqual(["orange"]);
  });

  test("starts from the cocktail, and a failed save keeps everything typed", async () => {
    const save = vi.fn().mockResolvedValue(false);
    const wrapper = render(save, negroni);

    await wrapper.find("input[name=name]").setValue("Negroni sbagliato");
    await submit(wrapper);

    expect(save).toHaveBeenCalledWith({
      name: "Negroni sbagliato", glass: "tumbler", instructions: "Stir.\nServe.", note: null, sourceUrl: "https://example.com/negroni",
      ingredients: [
        { name: "gin", quantity: 3.5, unit: "cl", optional: false },
        { name: "orange", quantity: null, unit: null, optional: true },
      ],
    }, undefined);
    expect(wrapper.emitted("update:modelValue")).toBeUndefined();
    expect((wrapper.find("input[name=name]").element as HTMLInputElement).value).toBe("Negroni sbagliato");
  });

  test("sends a chosen photo, or that the photo goes away", async () => {
    const save = vi.fn().mockResolvedValue(false);
    const wrapper = render(save, negroni);

    await button(wrapper, "Remove the photo").trigger("click");
    await submit(wrapper);
    expect(save.mock.calls.at(-1)![1]).toBeNull();

    const photo = new File(["x"], "negroni.png", { type: "image/png" });
    const input = wrapper.find("input[type=file]");
    Object.defineProperty(input.element, "files", { value: [photo] });
    await input.trigger("change");
    expect(wrapper.text()).toContain("negroni.png");
    await submit(wrapper);
    expect(save.mock.calls.at(-1)![1]).toBe(photo);
  });
});
