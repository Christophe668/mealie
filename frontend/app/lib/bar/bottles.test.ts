import { describe, expect, test } from "vitest";
import { bottleFamily, groupBottles } from "./bottles";
import type { BarBottleOut, BottleLevel } from "~/lib/api/types/household";

function bottle(name: string, kind: string, level: BottleLevel = "full"): BarBottleOut {
  return { id: name, groupId: "g", householdId: "h", name, kind, level };
}
const names = (bottles: BarBottleOut[]) => bottles.map(b => b.name);

describe("bottleFamily", () => {
  test.each([
    ["london dry gin", "gin"],
    ["ginger syrup", "mixer"],
    ["Rhum épicé", "rum"],
    ["white rum", "rum"],
    ["bourbon", "whisky"],
    ["whisky de seigle", "whisky"],
    ["liqueur de whisky", "liqueur"],
    ["vodka", "spirit"],
    ["cachaça", "spirit"],
    ["vermouth rouge", "wine"],
    ["port", "wine"],
    ["orange aperitif wine", "wine"],
    ["orange bitters", "mixer"],
    ["angostura", "mixer"],
    ["crème de cassis", "liqueur"],
    ["something unheard of", "liqueur"],
  ])("%s is %s", (kind, family) => {
    expect(bottleFamily(kind)).toBe(family);
  });
});

describe("groupBottles", () => {
  const all = [
    bottle("Martini Rosso", "sweet vermouth"),
    bottle("Tanqueray", "Gin"),
    bottle("Havana Club", "aged rum", "low"),
    bottle("Monkey 47", "gin "),
    bottle("Kraken", "spiced rum", "out"),
  ];
  const labels = { gin: "Gin", rum: "Rhum", whisky: "Whisky", spirit: "Autres", wine: "Vins", liqueur: "Liqueurs", mixer: "Sirops" };

  test("puts bottles in families, in a fixed order, and keeps finished ones apart", () => {
    const { groups, finished } = groupBottles(all, "", labels);

    expect(groups.map(group => [group.family, names(group.bottles)])).toEqual([
      ["gin", ["Monkey 47", "Tanqueray"]],
      ["rum", ["Havana Club"]],
      ["wine", ["Martini Rosso"]],
    ]);
    expect(names(finished)).toEqual(["Kraken"]);
  });

  test("finds a bottle by its name, its kind or its family, accents and case aside", () => {
    const found = (query: string) => {
      const { groups, finished } = groupBottles(all, query, labels);
      return [...groups.flatMap(group => names(group.bottles)), ...names(finished)];
    };

    expect(found("mónkey")).toEqual(["Monkey 47"]);
    expect(found("vermouth")).toEqual(["Martini Rosso"]);
    expect(found("rhum")).toEqual(["Havana Club", "Kraken"]);
    expect(found("zzz")).toEqual([]);
  });
});
