import { describe, expect, test } from "vitest";
import { formatAmount, groupCocktails, measure, parseAmount } from "./cocktails";
import type { BarCocktailOut, CocktailStatus } from "~/lib/api/types/household";

function cocktail(name: string, status: CocktailStatus, ...ingredients: string[]): BarCocktailOut {
  return {
    id: name, groupId: "g", householdId: "h", name, status, missing: [],
    ingredients: ingredients.map(i => ({ name: i, available: true })),
  };
}

const kir = cocktail("Kir", "almost", "Crème de cassis", "vin blanc");
const negroni = cocktail("Negroni", "ready", "gin", "Campari");
const mojito = cocktail("Mojito", "missing", "rhum blanc", "menthe");

describe("groupCocktails", () => {
  test("groups by what can be made", () => {
    expect(groupCocktails([kir, negroni, mojito], "")).toEqual({ ready: [negroni], almost: [kir], missing: [mojito] });
  });

  test.each([
    ["creme", [kir]],
    ["  NEGR ", [negroni]],
    ["menthe", [mojito]],
    ["whisky", []],
  ])("searching %j looks at names and ingredients, without accents or case", (query, expected) => {
    const groups = groupCocktails([kir, negroni, mojito], query);
    expect([...groups.ready, ...groups.almost, ...groups.missing]).toEqual(expected);
  });
});

describe("parseAmount", () => {
  test.each([
    ["1,5", 1.5],
    ["1.5", 1.5],
    [" 4 ", 4],
    ["3/4", 0.75],
    ["1 1/2", 1.5],
    ["", null],
    ["  ", null],
    ["abc", undefined],
    ["4 cl", undefined],
    ["0", undefined],
    ["-1", undefined],
    ["1/0", undefined],
    ["1,2,3", undefined],
    ["9999999", undefined],
  ])("%j gives %s", (text, expected) => {
    expect(parseAmount(text)).toBe(expected);
  });
});

test("formatAmount writes what parseAmount reads back", () => {
  expect(formatAmount(1.5, "fr-FR")).toBe("1,5");
  expect(formatAmount(1.5, "en-US")).toBe("1.5");
  expect(parseAmount(formatAmount(1234.25, "fr-FR"))).toBe(1234.25);
});

test.each([
  [3, "cl", "3 cl"],
  [2, "trait", "2 traits"],
  [2, "dash", "2 dashes"],
  [1, "dash", "1 dash"],
  [2, "cuillère de bar", "2 cuillères de bar"],
  [8, null, "8"],
  [null, "cl", "cl"],
  [null, null, ""],
])("the measure of %s %s is %j", (quantity, unit, expected) => {
  expect(measure({ name: "x", available: true, quantity, unit }, "en-US")).toBe(expected);
});
