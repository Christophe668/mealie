# TRMNL "Ce soir" screen

Shows the next planned meal and what is missing for it on the TRMNL ("Fridge"). Mealie does all the work
(`GET /api/households/trmnl/tonight`); [`tonight-full.liquid`](tonight-full.liquid) only lays it out.
Design: [`docs/superpowers/specs/2026-11-11-trmnl-tonight-design.md`](../superpowers/specs/2026-11-11-trmnl-tonight-design.md).

## What the screen says

Top left, a black tab says when (`CE SOIR`, `DEMAIN MIDI`, `SAMEDI SOIR`) next to the date.

| State | Left | Right |
|---|---|---|
| A recipe is planned | Recipe name, time, portions, last verdict, the photo when there is room; at the bottom `Déjà là :` (foods to use soon bold and underlined) | `À acheter`, `N sur M`: a tick-box row per food with the quantity, in shopping-aisle order (by kind of food); under the name `reste 50 ml` when the pantry is short and `déjà sur la liste` (dashed box) when already on a shopping list; then `À vérifier`: a `?` row per ingredient Mealie can't weigh against the recipe (kept without a quantity: `à la maison, quantité ?`; units that don't compare: `reste 1 l`; a recipe line without a food) |
| Everything is at home | same, without `Déjà là` | `✓ Rien à acheter`, then `À sortir`: the ingredients to take out, one line per kind of food. Never shown while something can't be checked (a line without a food, units that don't compare, a missing quantity). |
| Free-text entry (no recipe) | The entry's title and `Pas de recette liée dans le planning.` | `À finir vite`: what to use up, or `✓ Rien à finir` |
| Nothing planned in the next 7 days | Just the date and `Aucun repas prévu cette semaine`. `À finir vite` (2 days or less, worst first; `dépassé` black, `à vérifier` dashed, `aujourd'hui` outlined, `N j`), then the fridge | The other places. Only what reaches its use-by date (real or estimated) within 2 weeks, one line per kind of food (`FÉCULENTS  pâtes 1 kg [9 j] · riz 500 g [12 j]`). The rest of the pantry, and anything with no date to go by, is not shown. Nothing at all: `✓ Rien d'autre ne périme dans les 2 semaines` |

**What is listed.** Only pantry items with a quantity. Staples kept without one (`farine`, `sel`) are left out of
every list, but still count as at home: they never become "à acheter". When the recipe asks for an amount they go
under `À vérifier`; when it asks for none (`sel au goût`) they are simply at home.

**Kind of food.** The food's Mealie label when it has one (the shopping list aisle), else a built-in table of common
French and English names (`mealie/services/claude_context/food_type.py`), else `Autres`. Order: Légumes, Fruits,
Viandes, Poisson, Crèmerie, Fromages, Féculents, Conserves, Pâtisserie, Assaisonner, Condiments, Fruits secs, then
your own labels, then Autres.

**Nothing is cut off.** Text wraps, and a small script in the template shrinks each column's text until it fits, down
to 12 px. Only past that does a column hide its last lines behind `+ N autres`.

Next meal = the first meal still to come in the next 7 days, in the order breakfast, lunch, snack, dinner, side.
A meal ticked cooked is done; today's meal is also done once its hour has passed (breakfast 10:00, lunch 14:00,
snack 17:00, dinner and side 21:00). An entry with a recipe wins over a free-text one. The heading says when:
`CE MIDI · MERCREDI 11 NOV.`, `DEMAIN SOIR · JEUDI 12 NOV.`, `SAMEDI SOIR · 14 NOV.`.

## Setup

1. **Mealie token.** In Mealie: Profile → API Tokens → create one named `TRMNL`. Keep it out of the repo.
2. **TRMNL plugin.** trmnl.com → Plugins → Private Plugin → new:
   - Strategy: **Polling**
   - Polling URL: `https://mealie.christophepecsteen.site/api/households/trmnl/tonight`
   - Polling verb: GET; Polling headers: `authorization=Bearer <token>`
   - Refresh: every 60 minutes
   - Markup → Full: paste [`tonight-full.liquid`](tonight-full.liquid). The JSON's top-level keys are the Liquid
     variables (`kicker`, `recipe.name`, `toBuy`, …).
3. Add the plugin to the **Fridge** playlist.

## Letting TRMNL's servers reach Mealie

TRMNL cloud fetches the URL from outside, but `mealie.christophepecsteen.site` sits behind Cloudflare Access and the
"Block outside Belgium" WAF rule. Open only this path, as was done for `/mcp`:

- **Access**: a Bypass application for `mealie.christophepecsteen.site/api/households/trmnl/tonight`, built like
  the `/mcp` one in [`dev/cloudflare-access-bypass.sh`](../../dev/cloudflare-access-bypass.sh) (that script only
  lists the MCP paths). The Mealie token still protects the endpoint.
- **WAF**: add the same path to the exception of the "Block outside Belgium" rule.
- **Photo**: TRMNL fetches the recipe photo from `/api/households/trmnl/tonight/photo/<recipe id>.jpg`, without the
  token (it loads it like any `<img>`). It sits under `/tonight` so the Access bypass above covers it; the WAF
  exception must match the path by "starts with", not "equals". It is a JPEG because TRMNL's renderer drops
  Mealie's webp photos: they show in the markup editor's preview but never on the device.

## Checking it

```sh
curl -s -H "Authorization: Bearer $MEALIE_TOKEN" \
  https://mealie.christophepecsteen.site/api/households/trmnl/tonight | jq
```

Then use "Force refresh" on the plugin in TRMNL and look at its preview.
