import { flushPromises } from "@vue/test-utils";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import { useBar } from "./use-bar";
import type { BarBottleOut, BarCocktailOut } from "~/lib/api/types/household";

const api = vi.hoisted(() => ({
  getBottles: vi.fn(),
  getCocktails: vi.fn(),
  createBottle: vi.fn(),
  updateBottle: vi.fn(),
  deleteBottle: vi.fn(),
  uploadBottleImage: vi.fn(),
  deleteBottleImage: vi.fn(),
  createCocktail: vi.fn(),
  uploadCocktailImage: vi.fn(),
  importCocktail: vi.fn(),
}));
const toast = vi.hoisted(() => ({ alert: { error: vi.fn() }, alertUnreportedError: vi.fn() }));
vi.mock("~/composables/api", () => ({
  useUserApi: () => ({ householdBar: api }),
  useStaticRoutes: () => ({ bottleImage: (id: string, version: string) => `/photo/${id}?${version}` }),
}));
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

afterEach(() => {
  vi.unstubAllGlobals();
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

  test("a bottle change sends its new photo, or that it goes away", async () => {
    api.updateBottle.mockResolvedValue(ok(gin));
    api.uploadBottleImage.mockResolvedValue(ok(gin));
    api.deleteBottleImage.mockResolvedValue(ok(gin));
    const bar = useBar();
    await flushPromises();
    const photo = new File(["x"], "gin.jpg");

    await bar.updateBottle("gin", {}, photo);
    expect(api.uploadBottleImage).toHaveBeenCalledExactlyOnceWith("gin", photo);
    await bar.updateBottle("gin", {}, null);
    expect(api.deleteBottleImage).toHaveBeenCalledExactlyOnceWith("gin");
    await bar.updateBottle("gin", {});
    expect(api.uploadBottleImage).toHaveBeenCalledOnce();
    expect(api.deleteBottleImage).toHaveBeenCalledOnce();
  });

  test("a bottle saved without its photo counts as saved, so it is not added twice", async () => {
    api.createBottle.mockResolvedValue(ok(gin, 201));
    api.uploadBottleImage.mockResolvedValue(failure());
    const bar = useBar();

    expect(await bar.addBottle({ name: "Tanqueray", kind: "gin" }, new File(["x"], "n.png"))).toEqual(gin);
    expect(toast.alert.error).toHaveBeenCalledWith("bar.bottle-photo-failed");
  });

  test("undoing a removal puts the photo back too", async () => {
    const withPhoto = { ...gin, image: "v1" };
    api.getBottles.mockResolvedValue(ok([withPhoto]));
    api.deleteBottle.mockResolvedValue(ok(withPhoto));
    api.createBottle.mockResolvedValue(ok({ ...gin, id: "new" }, 201));
    api.uploadBottleImage.mockResolvedValue(ok(gin));
    const fetched = vi.fn().mockResolvedValue({ ok: true, blob: async () => new Blob(["photo"]) });
    vi.stubGlobal("fetch", fetched);
    const bar = useBar();
    await flushPromises();

    await bar.removeBottle("gin");
    await bar.restoreBottle(withPhoto);

    expect(fetched.mock.calls[0]![0]).toBe("/photo/gin?v1");
    const [id, file] = api.uploadBottleImage.mock.calls[0]!;
    expect(id).toBe("new");
    expect(file.name).toBe("photo.webp");
    expect(file.size).toBe(5);
  });

  test("a photo that can't be read doesn't stop the removal", async () => {
    api.getBottles.mockResolvedValue(ok([{ ...gin, image: "v1" }]));
    api.deleteBottle.mockResolvedValue(ok(gin));
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("offline")));
    const bar = useBar();
    await flushPromises();

    expect(await bar.removeBottle("gin")).toEqual(gin);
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
