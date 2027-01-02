import { flushPromises } from "@vue/test-utils";
import { beforeEach, describe, expect, test, vi } from "vitest";
import { useBar } from "./use-bar";
import type { BarBottleOut, BarCocktailOut } from "~/lib/api/types/household";

const api = vi.hoisted(() => ({
  getBottles: vi.fn(),
  getCocktails: vi.fn(),
  updateBottle: vi.fn(),
  createCocktail: vi.fn(),
  uploadCocktailImage: vi.fn(),
  importCocktail: vi.fn(),
}));
const toast = vi.hoisted(() => ({ alert: { error: vi.fn() }, alertUnreportedError: vi.fn() }));
vi.mock("~/composables/api", () => ({ useUserApi: () => ({ householdBar: api }) }));
vi.mock("~/composables/use-toast", () => toast);
vi.mock("vue-i18n", async importOriginal => ({
  ...(await importOriginal<object>()),
  useI18n: () => ({ t: (key: string) => key }),
}));

const gin: BarBottleOut = { id: "gin", groupId: "g", householdId: "h", name: "Tanqueray", kind: "gin", level: "full", note: "Top" };
const negroni = { id: "n", name: "Negroni", status: "ready", missing: [], ingredients: [] } as unknown as BarCocktailOut;
const ok = <T>(data: T, status = 200) => ({ data, error: null, response: { status } });
const failure = (detail?: unknown) => ({ data: null, error: { response: { data: { detail } } }, response: null });

beforeEach(() => {
  vi.clearAllMocks();
  api.getBottles.mockResolvedValue(ok([gin]));
  api.getCocktails.mockResolvedValue(ok([negroni]));
});

describe("useBar", () => {
  test("a load overtaken by a newer one is dropped", async () => {
    let finishOld!: (value: unknown) => void;
    api.getBottles.mockReturnValueOnce(new Promise(resolve => (finishOld = resolve)));
    const bar = useBar();
    await bar.refresh();
    finishOld(ok([]));
    await flushPromises();

    expect(bar.bottles.value).toEqual([gin]);
    expect(bar.loading.value).toBe(false);
  });

  test("a bottle change sends every field and reloads the cocktails too", async () => {
    api.updateBottle.mockResolvedValue(ok({ ...gin, level: "out" }));
    const bar = useBar();
    await flushPromises();
    await bar.setLevel("gin", "out");

    expect(api.updateBottle).toHaveBeenCalledWith("gin", {
      name: "Tanqueray", kind: "gin", level: "out", openedOn: null, note: "Top",
    });
    expect(api.getCocktails).toHaveBeenCalledTimes(2);
  });

  test("a cocktail saved without its photo counts as saved, so it is not added twice", async () => {
    api.createCocktail.mockResolvedValue(ok(negroni, 201));
    api.uploadCocktailImage.mockResolvedValue(failure());
    const bar = useBar();

    expect(await bar.createCocktail({ name: "Negroni" }, new File(["x"], "n.png"))).toEqual(negroni);
    expect(toast.alert.error).toHaveBeenCalledWith("bar.photo-failed");
  });

  test("an import gives the cocktail, or Mealie's message", async () => {
    const bar = useBar();
    api.importCocktail.mockResolvedValueOnce(ok(negroni, 201));
    expect(await bar.importCocktail("https://x")).toEqual({ cocktail: negroni, alreadyThere: false });
    api.importCocktail.mockResolvedValueOnce(ok(negroni, 200));
    expect(await bar.importCocktail("https://x")).toEqual({ cocktail: negroni, alreadyThere: true });
    api.importCocktail.mockResolvedValueOnce(failure({ message: "No cocktail found on that page." }));
    expect(await bar.importCocktail("https://x")).toEqual({ error: "No cocktail found on that page." });
    api.importCocktail.mockResolvedValueOnce(failure([{ msg: "bad" }]));
    expect(await bar.importCocktail("https://x")).toEqual({ error: "bar.import-failed" });
  });
});
