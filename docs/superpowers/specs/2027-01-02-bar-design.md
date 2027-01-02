# Bar: bottles and cocktails, separate from food

Date: 2027-01-02. Status: approved by Christophe (2027-01-02). Base: fork `main` (05ad5847d). Follows the data, MCP and UI conventions of `2026-10-24-pantry-slice-design.md` and `2026-10-24-ui-redesign-design.md`.

Marks: **[C]** = decided by Christophe; **[call]** = proposed by Claude, open to correction.

## 1. Intent

Christophe has different kinds of alcohol at home and wants a cocktail mode in Mealie. It must be "a different feature" **[C]**: not recipes, not pantry food.

**Goals**
1. A list of the bottles at home.
2. A collection of cocktails.
3. See at a glance which cocktails can be made now, and which miss one thing. **[call, shown and accepted]**
4. Claude can read and update the bar through the existing connector. **[C]**

**Anti-goals** (failure even if the code works)
- A cocktail or bottle shows up in recipes, recipe search, meal plan, Today's recipe shelves, pantry, "Use first", the TRMNL screen, or the output of any existing MCP tool.
- Using Bar creates foods, units, tags or categories in the group's recipe data.

**Non-goals (this version)**: cook mode, comments, timeline, ratings, drink logging, deducting volumes after making a drink, planning cocktails, public or shared cocktail pages, a preloaded cocktail catalogue, shopping-list integration. Consequence of the last one: a bottle bought through the shopping list and "put away" still lands in the pantry, as today. There is no "move to bar" action either: his pantry held no alcohol and his recipes no cocktails when checked on 2027-01-02.

**Accepted consequence [call]**: separation works both ways. A recipe that needs white wine or rum does not see the bottle in Bar, and shows it as not in the pantry.

## 2. Approaches

- **A. Own tables, own pages (picked [C]).** Cannot leak into food features, barely touches upstream files, easy merges. Costs: cocktails are simpler than recipes.
- **B. Recipes and pantry items marked "bar", hidden elsewhere.** Gets import, photos and cook mode for free, but every list, search, planner and MCP tool must remember the filter; one miss breaks the intent.
- **C. A "Cocktails" recipe category only.** Dropped: it is not a separate feature.

## 3. Data

Three household-scoped tables, one Alembic migration, SQLite and Postgres. `Household` relationships carry `info={"filterable": False}` like `pantry_items`.

`bar_bottles`

| column | type | notes |
|---|---|---|
| id, group_id, household_id | GUID | scoping as `pantry_items` |
| name | str, not null | what the label says: "Tanqueray" |
| kind | str, not null | what it is: "gin", "vermouth rouge"; free text with suggestions |
| level | `full` / `low` / `out`, default `full` | `out` keeps the bottle listed, but it no longer counts as available |
| opened_on | date, nullable | matters for vermouth and other wines |
| note | str, nullable | |

`bar_cocktails`

| column | type | notes |
|---|---|---|
| id, group_id, household_id | GUID | |
| name | str, not null | duplicate names allowed |
| glass | str, nullable | free text |
| instructions | text, nullable | plain text, one step per line |
| note | text, nullable | |
| source_url | str, nullable | http(s) only |
| image | str, nullable | cache key; null = no photo |

`bar_cocktail_ingredients`: `id`, `cocktail_id` (fk, cascade delete), `position`, `name` (not null), `quantity` (float, nullable), `unit` (free text, nullable: "cl", "dash"), `optional` (bool, default false, for garnishes).

Names, kinds and units are plain text on purpose: linking to `ingredient_foods` would put gin in the recipe food list. Names and kinds are stripped and must not be blank. Quantities are for one drink; there is no scaling. All bottles and cocktails are visible to, and editable by, every member of the household, as the pantry is.

Photos live in their own data folder (`data/cocktails/{id}/`), using the same minifier and the same three sizes as recipe photos, with a media route of their own. Deleting a cocktail deletes its folder. Backup already covers all tables and the whole data folder; `data/cocktails` must be added to `ensure_directories` (`mealie/core/settings/directories.py`), because restore expects each folder to exist.

## 4. What can I make?

Computed by the backend on read, never stored, so the UI and Claude agree. For each ingredient:

1. Normalise the name (`IngredientFoodModel.normalize`, plus singular/plural variants), then map it through a small built-in French/English alias table kept beside the service: rum/rhum, lime/citron vert, lemon/citron, sugar/sucre, sweet vermouth/vermouth rouge, and so on.
2. Strip only a known leading or trailing juice/peel/wedge word ("lime juice", "jus de citron vert", "zeste de citron") so it matches the fruit, and a short list of descriptors that do not change what the thing is ("fresh", "freshly squeezed", "chilled", "frais", "pressé").
   The existing `food_name_variants` is English only and changes only the end of the string; French plurals ("citrons verts") need a per-word rule or alias entries.
3. It is **available** when it equals the `kind` or the `name` of a bottle whose level is not `out`, or the name of a pantry item (the linked food's name, or the item's own name).
4. Ice and water always count as available.

Matching is equality after these steps, never substring: "ginger" must not match "gin". A specific kind also satisfies its general one through an explicit parent table ("bourbon" satisfies "whiskey", "white rum" satisfies "rum"), not the other way round.

**Alternatives**: a name such as "bourbon or rye whiskey" / "bourbon ou rye" is stored as written and split on the word "or"/"ou" when matching; any one of them being available is enough. No extra column.

Optional ingredients never count as missing. Status is `ready` (0 missing), `almost` (exactly 1), or `missing` (2 or more), with the missing ingredient names listed. A cocktail with no required ingredients is `missing` with an empty list. Pantry quantities and dates are ignored: presence is enough, as elsewhere in the fork. Reading the pantry here never changes it.

## 5. API

Under `/api/households/bar`, controller → service → repository, schemas in `mealie/schema/household/bar.py`:

- `GET/POST /bottles`, `GET/PUT/DELETE /bottles/{id}`. Default order: kind, then name. No merging: two gins are two bottles.
- `GET/POST /cocktails`, `GET/PUT/DELETE /cocktails/{id}`. Lists and single reads carry `status`, `missing`, and `available` per ingredient. `PUT` replaces the ingredient list.
- `PUT /cocktails/{id}/image` (upload), `DELETE /cocktails/{id}/image`.
- `POST /cocktails/import` `{url}`: reads the page with the existing scraper and its `safehttp` protections, tags and categories off, saves a cocktail and returns it.

Import rules **[call]**:
- **Ingredient lines** go through a small cocktail line parser of our own, in French and English: quantity (fractions and ranges included; a range keeps the lower number), a known bar unit (cl, ml, oz, dash/trait, barspoon/cuillère, leaf/feuille, slice/tranche...), then the name without a leading "of"/"de"/"d'". The app's ingredient parser is not used: it only understands English and renames ingredients to similar foods of the group. A line it cannot read is kept whole as the name.
- **Garnishes** are marked optional: a line containing "garnish", "to serve", "décoration", "pour décorer" or "pour servir".
- **Pages for several drinks**: when the page states more than one serving, quantities are divided by it, rounded to 2 decimals. Units are kept as written.
- **No recipe on the page**: the scraper does not fail here; its OpenGraph fallback returns a stub ("Could not detect ingredients"). Import must detect that stub and return a readable error, saving nothing.
- **Recipe folder**: `create_from_html` creates `data/recipes/{new id}/` and downloads the photo there. Import must avoid that (calling the scraper underneath) or move the photo and delete the folder on success and failure alike.
- A failed photo does not fail the import.

Both collections are small, so lists return everything (no paging UI).

## 6. MCP

No new scope, so the connector does not need reconnecting **[call]**: reading uses `recipes:read`, bottles use `pantry:write`, cocktails use `recipes:write`.

- `get_bar()` → `{bottles, cocktails}`, cocktails as summaries with status and missing names.
- `get_cocktail(id)` → everything.
- `update_bar_bottles(add?, update?, remove?)` → same validate-everything-then-write contract as `update_pantry`.
- `save_cocktail(id?, ...fields, image_url?)` → creates without an id, partially updates with one.
- `import_cocktail_from_url(url)`, `delete_cocktail(id)`.

Docstrings tell Claude to use these for drinks rather than `create_recipe`, `import_recipe_from_url` or `update_pantry`. The docstrings of those three gain one line pointing alcohol and cocktails to the bar tools. Existing tools' results do not change.

## 7. UI

Fork design system (Ds* primitives, one saffron element per screen). Strings in en-US and fr-FR; French name **"Bar"**.

`/household/bar`, tabs kept in the URL (`?tab=bottles`), Cocktails first:

```
Bar                                        [+ Add]
[ Cocktails ]  [ Bottles ]        Search

You can make now
  [photo] Negroni      gin, Campari, vermouth rouge
Missing one thing
  [photo] Manhattan    needs rye whiskey
Other cocktails (folded)
```
```
Bar / Bottles
GIN
  Tanqueray            Full
VERMOUTH ROUGE
  Martini Rosso        Low   Opened 3 months ago
Finished (folded)
  Havana Club 3        rum
```

- **Cocktail page** `/household/bar/{id}`: photo, glass, ingredients with an available/missing mark, steps, note, source link; Edit and Delete. Editing happens in a form page or dialog (builder's choice).
- **Add** on the Cocktails tab offers "From a link" and "Write it myself"; on Bottles it opens the bottle form (name, kind with suggestions, level, opened on, note).
- **Bottle row**: tap opens the editor; a visible menu button offers Full, Low, Finished, Opened today, Remove. Nothing depends on hover.
- Removing a bottle shows Undo, as in the pantry. Deleting a cocktail asks for confirmation, because its photo goes with it.
- **Empty states**: no cocktails → "Add your first cocktail" with both ways to add; no bottles → "Add your first bottle".
- **Navigation [C]**: desktop side menu entry after Pantry (the side menu and the tab bar share `primaryItems` in `AppShell.vue`, so that list needs splitting). The phone tab bar stays at five tabs; Today shows a small "Bar" link below the week strip at phone widths only. No cocktail content appears on Today. Household members only; never on public group pages.

## 8. Tests

- Matching: both languages, plural, juice/peel, "ginger" is not "gin", parent kinds one way only, `out` bottles, optional ingredients, pantry items with and without a food.
- Import: French and English lines, garnishes, several servings, alternatives, the no-recipe stub, and no leftover folder under `data/recipes`.
- REST: CRUD, validation, household isolation, image upload and delete, import success and failure.
- **Separation**: after creating, importing and editing bar data, the group's recipes, foods, units, tags, categories and pantry are unchanged.
- MCP: each tool, scopes, household isolation, nothing written when one entry is invalid.
- Frontend: grouping by status, bottle level actions, navigation on desktop and phone.
- Migration up and down on SQLite and Postgres; backup and restore round trip.

## 9. Left to the builder

File layout and component split, the exact alias, parent and suggestion lists (cover common spirits, liqueurs, vermouths, bitters, mixers and citrus in both languages), glass suggestions, copy details, icons, length limits (follow `recipe_writer.py`).

## 10. Implemented (2027-01-02)

Built as designed. Where the code differs, and why:

- **Matching** ignores text in brackets, text after a comma, and "top up with". Imported lines carry these ("lime juice, freshly squeezed") and would never match otherwise.
- **Import** also divides by a yield counted in drinks or glasses, not only in servings, so the amounts are always for one drink.
- **Kind suggestions** live in the frontend (`frontend/app/lib/bar/kinds.ts`), one list per language. Only the bottle form uses them.
- **`save_cocktail`** also takes plain lines ("3 cl gin"), read by the same parser as an import.
- **Import errors** show next to the link only. This needed a request option, `suppressErrorAlert`, or the same text also popped up as a toast.
- **Shared code moved**: the text limits to `mealie/services/claude_context/text_limits.py`, and the photo download of `set_recipe_image` to `download_image` in `mealie/mcp/tools/recipe_write.py`.
- **Page title**: a page opened at `/household/bar/` lost its title when a tab linked to `/household/bar`. `useAppShellTitle` now treats the two paths as one, for every page.

Checked on SQLite and Postgres 15 (upgrade, downgrade, upgrade, and no difference between models and migration for the bar tables), and by hand in the built app at 360 px and 1280 px, in French and English, with real pages from liquor.com and 750g.com. Some sites refuse the import (bbcgoodfood.com did); the dialog says so.

## 11. Bottle photos (2027-01-02)

A bottle can have one photo, stored and served like a cocktail's.

- `bar_bottles.image` (str, nullable) is the cache key; files live in `data/bottles/{id}/`, served by `/api/media/bottles/{id}/images/{file}`. Removing a bottle deletes its folder.
- `PUT /bottles/{id}/image` (upload), `DELETE /bottles/{id}/image`. Changing a bottle's fields keeps its photo.
- MCP: `update_bar_bottles` takes `image_url` in `add` and `update` entries (null removes the photo), at most 10 per call. Every picture is downloaded and checked before anything is written. `get_bar` gives `has_image`. No new tool, so an open connection can use it without reloading its tool list.
- UI: the bottle row shows the whole bottle, never cropped, on white, or a bottle icon. `BarPhotoField` is the photo field of both the bottle and the cocktail form, now with a preview. On a phone the file button offers the camera.
- Undo after Remove brings the photo back: the page reads it before the bottle is deleted.

## 12. Easier to reach and to manage (2027-01-02)

Replaces the navigation and bottle list of § 7.

- **Navigation:** Bar shares the phone tab "Réserve" (Stock) with the pantry. The tab reopens the one used last, and a switch at the top of both pages goes to the other. A tab of its own came first, but six tabs were too small. The link on Today is gone. The "+" menu has "Add a bottle" (`/household/bar?tab=bottles&add=1`).
- **Bottles** are a photo grid by family (gin, rum, whisky, other spirits, wines and aperitifs, liqueurs, syrups and bitters), with a search and chips for one family or for what runs low. Kinds are too many to browse by: about 35 for 52 bottles. The family is worked out from the kind (`frontend/app/lib/bar/bottles.ts`), not stored; an unknown kind counts as a liqueur. Searching "rhum" also finds "aged rum", through the family's name.
- **Tapping a bottle** opens a sheet: level in one tap, Opened today, Edit, Remove. The form is one step further.
