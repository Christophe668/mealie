import type { BarBottleOut, BottleLevel } from "~/lib/api/types/household";

export const BOTTLE_LEVELS: BottleLevel[] = ["full", "low", "out"];

export interface BottleGroup {
  /** The kind as it was first written. */
  kind: string;
  bottles: BarBottleOut[];
}

const byName = (a: BarBottleOut, b: BarBottleOut) => a.name.localeCompare(b.name);

/** Bottles by kind, both alphabetical, with the finished ones apart. "Gin" and "gin" are one kind. */
export function groupBottles(bottles: BarBottleOut[]): { groups: BottleGroup[]; finished: BarBottleOut[] } {
  const groups = new Map<string, BottleGroup>();
  for (const bottle of bottles.filter(b => b.level !== "out")) {
    const kind = bottle.kind.trim();
    const key = kind.toLocaleLowerCase();
    const group = groups.get(key) ?? { kind, bottles: [] };
    group.bottles.push(bottle);
    groups.set(key, group);
  }
  return {
    groups: [...groups.values()]
      .map(group => ({ ...group, bottles: group.bottles.sort(byName) }))
      .sort((a, b) => a.kind.localeCompare(b.kind)),
    finished: bottles.filter(b => b.level === "out").sort(byName),
  };
}
