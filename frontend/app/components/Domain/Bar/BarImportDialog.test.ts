import { flushPromises, mount } from "@vue/test-utils";
import { afterEach, describe, expect, test, vi } from "vitest";
import BarImportDialog from "./BarImportDialog.vue";
import type { ImportResult } from "~/composables/use-bar";
import type { BarCocktailOut } from "~/lib/api/types/household";

const stubs = { "v-dialog": { template: "<div><slot /></div>" }, "v-icon": { template: "<i />" } };
const negroni = { id: "n", name: "Negroni" } as BarCocktailOut;

function render(importCocktail: (url: string) => Promise<ImportResult>) {
  return mount(BarImportDialog, {
    props: { "importCocktail": importCocktail, "modelValue": true, "onUpdate:modelValue": vi.fn() },
    global: { stubs },
    attachTo: document.body,
  });
}

afterEach(() => {
  document.body.innerHTML = "";
});

describe("BarImportDialog", () => {
  test("hands over the imported cocktail and closes; a second submit meanwhile is ignored", async () => {
    let finish!: (result: ImportResult) => void;
    const importCocktail = vi.fn(() => new Promise<ImportResult>(resolve => (finish = resolve)));
    const wrapper = render(importCocktail);

    await wrapper.find("input").setValue(" https://example.com/negroni ");
    await wrapper.find("form").trigger("submit");
    await wrapper.find("form").trigger("submit");
    expect(importCocktail).toHaveBeenCalledExactlyOnceWith("https://example.com/negroni");
    expect(wrapper.find("button[type=submit]").text()).toBe("Importing…");

    finish({ cocktail: negroni, alreadyThere: true });
    await flushPromises();
    expect(wrapper.emitted("imported")).toEqual([[negroni, true]]);
    expect(wrapper.emitted("update:modelValue")).toEqual([[false]]);
  });

  test("a failure shows the server's message and keeps the link", async () => {
    const wrapper = render(vi.fn().mockResolvedValue({ error: "No cocktail found on that page." }));

    await wrapper.find("input").setValue("https://example.com/soup");
    await wrapper.find("form").trigger("submit");
    await flushPromises();

    expect(wrapper.find("[role=alert]").text()).toBe("No cocktail found on that page.");
    expect((wrapper.find("input").element as HTMLInputElement).value).toBe("https://example.com/soup");
    expect(wrapper.emitted("update:modelValue")).toBeUndefined();
  });

  test("something that is not a link is not sent", async () => {
    const importCocktail = vi.fn();
    const wrapper = render(importCocktail);

    await wrapper.find("input").setValue("negroni");
    await wrapper.find("form").trigger("submit");

    expect(importCocktail).not.toHaveBeenCalled();
    expect(wrapper.find("[role=alert]").text()).toContain("Use a link that starts with");
  });
});
