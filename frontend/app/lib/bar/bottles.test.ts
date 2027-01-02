import { describe, expect, test } from "vitest";
import { groupBottles } from "./bottles";
import type { BarBottleOut, BottleLevel } from "~/lib/api/types/household";

function bottle(name: string, kind: string, level: BottleLevel = "full"): BarBottleOut {
  return { id: name, groupId: "g", householdId: "h", name, kind, level };
}

describe("groupBottles", () => {
  test("puts the same kind together whatever its case, in alphabetical order", () => {
    const { groups } = groupBottles([
      bottle("Martini Rosso", "vermouth rouge"),
      bottle("Tanqueray", "Gin"),
      bottle("Monkey 47", "gin "),
    ]);

    expect(groups.map(group => [group.kind, group.bottles.map(b => b.name)])).toEqual([
      ["Gin", ["Monkey 47", "Tanqueray"]],
      ["vermouth rouge", ["Martini Rosso"]],
    ]);
  });

  test("keeps finished bottles apart", () => {
    const { groups, finished } = groupBottles([bottle("Tanqueray", "gin", "low"), bottle("Havana Club", "rum", "out")]);

    expect(groups.flatMap(group => group.bottles.map(b => b.name))).toEqual(["Tanqueray"]);
    expect(finished.map(b => b.name)).toEqual(["Havana Club"]);
  });
});
