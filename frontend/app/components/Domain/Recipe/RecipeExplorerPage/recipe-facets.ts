import type { ISearchableItem } from "~/composables/use-search";

export type RecipeFacetKey = "categories" | "tags" | "tools" | "foods" | "households";

/** One thing the recipe list can be filtered by, with its choices and what is chosen. */
export interface RecipeFacet {
  key: RecipeFacetKey;
  label: string;
  items: ISearchableItem[];
  selected: ISearchableItem[];
  /** Match all the chosen items rather than any; undefined where only one can be chosen. */
  requireAll?: boolean;
  single?: boolean;
}
