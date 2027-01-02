import type { BarCocktailOut, BarIngredientOut, CocktailStatus } from "~/lib/api/types/household";

/** Lower case, no accents: "creme" finds "Crème de cassis". */
export function plain(text: string) {
  return text.normalize("NFD").replace(/\p{Diacritic}/gu, "").toLocaleLowerCase();
}

/** The cocktails whose name or an ingredient holds the query, by what can be made. The order is kept. */
export function groupCocktails(cocktails: BarCocktailOut[], query: string): Record<CocktailStatus, BarCocktailOut[]> {
  const wanted = plain(query.trim());
  const found = cocktails.filter(cocktail =>
    [cocktail.name, ...cocktail.ingredients.map(ingredient => ingredient.name)].some(name => plain(name).includes(wanted)));
  const having = (status: CocktailStatus) => found.filter(cocktail => cocktail.status === status);
  return { ready: having("ready"), almost: having("almost"), missing: having("missing") };
}

/** What the server accepts at most. */
const MAX_AMOUNT = 100_000;

/** "1,5", "1.5", "3/4" and "1 1/2" as a number; null when empty, undefined when it isn't an amount. */
export function parseAmount(text: string): number | null | undefined {
  const typed = text.trim();
  if (!typed) {
    return null;
  }
  const fraction = typed.match(/^(?:(\d+)\s+)?(\d+)\/(\d+)$/);
  let amount = Number.NaN;
  if (fraction) {
    amount = Number(fraction[1] ?? 0) + Number(fraction[2]) / Number(fraction[3]);
  }
  else if (/^\d*[.,]?\d+$/.test(typed)) {
    amount = Number(typed.replace(",", "."));
  }
  return amount > 0 && amount <= MAX_AMOUNT ? amount : undefined;
}

export function formatAmount(amount: number, locale: string): string {
  return new Intl.NumberFormat(locale, { maximumFractionDigits: 2, useGrouping: false }).format(amount);
}

/** Measures written as words that take more than an "s". They keep the page's language, so they aren't translated. */
const PLURALS: Record<string, string> = {
  "dash": "dashes",
  "splash": "splashes",
  "pinch": "pinches",
  "leaf": "leaves",
  "cuillère de bar": "cuillères de bar",
};
const REGULAR = new Set([
  "trait", "goutte", "drop", "part", "dose", "shot", "cup", "tasse", "pincée", "sprig", "brin", "branche", "feuille",
  "slice", "tranche", "rondelle", "wedge", "quartier", "bar spoon",
]);

/** "3 cl", "2 traits", "8", or "" when there is no amount and no unit. */
export function measure(ingredient: BarIngredientOut, locale: string): string {
  const { quantity, unit } = ingredient;
  const many = !!quantity && quantity > 1;
  const word = many && unit ? (PLURALS[unit] ?? (REGULAR.has(unit) ? `${unit}s` : unit)) : unit;
  return [quantity ? formatAmount(quantity, locale) : "", word].filter(Boolean).join(" ");
}

export function isWebLink(text: string): boolean {
  return /^https?:\/\/[^\s/]+/i.test(text);
}
