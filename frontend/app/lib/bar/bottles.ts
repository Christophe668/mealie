import { plain } from "./cocktails";
import type { BarBottleOut, BottleLevel } from "~/lib/api/types/household";

export const BOTTLE_LEVELS: BottleLevel[] = ["full", "low", "out"];

/** How the bar is laid out, in this order. Kinds are free text, often one per bottle: too many to browse by. */
export const BOTTLE_FAMILIES = ["gin", "rum", "whisky", "spirit", "wine", "liqueur", "mixer"] as const;
export type BottleFamily = typeof BOTTLE_FAMILIES[number];

export interface BottleGroup {
  family: BottleFamily;
  bottles: BarBottleOut[];
}

/** First match wins, on whole words without accents: "ginger syrup" is no gin, "liqueur de whisky" no whisky. */
const FAMILY_WORDS: [BottleFamily, RegExp][] = [
  ["mixer", /\b(syrups?|sirops?|bitters?|angostura|grenadine|orgeat)\b/],
  ["liqueur", /\b(liqueurs?|creme|cream)\b/],
  ["gin", /\b(gins?|genievre|genever|jenever)\b/],
  ["rum", /\b(rums?|rhums?)\b/],
  ["whisky", /\b(whiske?ys?|bourbon|scotch|rye)\b/],
  ["wine", /\b(wine|vin|vermouth|aperitifs?|aperitivo|campari|aperol|lillet|porto?|sherry|xeres|marsala|madere|madeira|prosecco|champagne|cremant|cava)\b/],
  ["spirit", /\b(vodka|cachaca|tequila|mezcal|cognac|armagnac|brandy|calvados|rakia|grappa|pisco|eau de vie|absinthe?|pastis|ouzo|aquavit|sake)\b/],
];

export function bottleFamily(kind: string): BottleFamily {
  const text = plain(kind);
  return FAMILY_WORDS.find(([, words]) => words.test(text))?.[0] ?? "liqueur";
}

const byKindThenName = (a: BarBottleOut, b: BarBottleOut) =>
  a.kind.trim().localeCompare(b.kind.trim(), undefined, { sensitivity: "base" }) || a.name.localeCompare(b.name);

/**
 * The bottles matching the query by family, with the finished ones apart. `labels` are the families as shown:
 * searching "rhum" then also finds a bottle whose kind was written "aged rum".
 */
export function groupBottles(
  bottles: BarBottleOut[],
  query: string,
  labels: Record<BottleFamily, string>,
): { groups: BottleGroup[]; finished: BarBottleOut[] } {
  const wanted = plain(query.trim());
  const found = bottles
    .map(bottle => ({ bottle, family: bottleFamily(bottle.kind) }))
    .filter(({ bottle, family }) => [bottle.name, bottle.kind, labels[family]].some(text => plain(text).includes(wanted)))
    .sort((a, b) => byKindThenName(a.bottle, b.bottle));
  return {
    groups: BOTTLE_FAMILIES
      .map(family => ({
        family,
        bottles: found.filter(entry => entry.family === family && entry.bottle.level !== "out").map(entry => entry.bottle),
      }))
      .filter(group => group.bottles.length),
    finished: found.map(entry => entry.bottle).filter(bottle => bottle.level === "out"),
  };
}
