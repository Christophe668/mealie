"""Foods: the group's ingredient vocabulary that recipes, the pantry and shopping lists link through.

A recipe ingredient, a pantry item and a shopping list item only recognise each other when they point at the
same food, so Claude looks foods up (`search_foods`) before writing a recipe and adds the missing ones
(`create_food`) under the name the pantry will use.
"""

import re
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from mealie.db.models.recipe.ingredient import IngredientFoodModel
from mealie.mcp.auth import require_scope
from mealie.mcp.context import McpContext
from mealie.mcp.errors import McpToolError
from mealie.mcp.server import mcp_server
from mealie.mcp.tools import run_in_context
from mealie.mcp.tools.recipe_write import to_tool_error
from mealie.schema.recipe.recipe_ingredient import CreateIngredientFoodAlias, IngredientFood, SaveIngredientFood
from mealie.schema.response.pagination import PaginationQuery
from mealie.services.claude_context.recipe_writer import FoodOrUnitName, ShortText, food_name_variants
from mealie.services.claude_context.shelf_life import FOOD_EXTRA_OPENED, FOOD_EXTRA_UNOPENED

MAX_RESULTS = 100
MAX_ALIASES = 20
MAX_SHELF_LIFE_DAYS = 3650

# how a food matches the query, best first
_EXACT, _WORD, _PREFIX, _CONTAINS = "exact", "word", "prefix", "contains"
_RANK = {_EXACT: 0, _WORD: 1, _PREFIX: 2, _CONTAINS: 3}


def _norm(value: str) -> str:
    return IngredientFoodModel.normalize(value)


def _names(food: IngredientFood) -> list[str]:
    """The food's name, plural name and aliases, normalized."""
    names = [food.name, food.plural_name or "", *(alias.name for alias in food.aliases or [])]
    return [n for n in (_norm(name) for name in names) if n]


def _match(food: IngredientFood, query: str) -> str | None:
    """How `food` matches the normalized `query`, or None.

    exact: a name is the query, or its simple singular/plural ("tomates" finds "tomate");
    word: a name is a whole word or words of the query ("champignon de paris" finds "champignon");
    prefix / contains: the query starts / is inside a name ("parm" finds "parmesan")."""
    names = _names(food)
    variants = {query, *food_name_variants(query)}
    if any(name in variants for name in names):
        return _EXACT
    if any(re.search(rf"(?<!\w){re.escape(name)}(?!\w)", query) for name in names):
        return _WORD
    if any(name.startswith(query) for name in names):
        return _PREFIX
    if any(query in name for name in names):
        return _CONTAINS
    return None


def _all_foods(ctx: McpContext) -> list[IngredientFood]:
    return ctx.repos.ingredient_foods.page_all(PaginationQuery(page=1, per_page=-1)).items


def _pantry_names_by_food(ctx: McpContext) -> dict[str, list[str]]:
    """The household's pantry item names, by food id."""
    by_food: dict[str, list[str]] = {}
    for item in ctx.repos.pantry_items.ordered():
        if item.food_id is not None:
            by_food.setdefault(str(item.food_id), []).append(item.name)
    return by_food


def _food_dict(food: IngredientFood, in_pantry: list[str], match: str | None = None) -> dict[str, Any]:
    extras = food.extras or {}
    result: dict[str, Any] = {
        "id": str(food.id),
        "name": food.name,
        "plural_name": food.plural_name,
        "aliases": [alias.name for alias in food.aliases or []],
        "label": food.label.name if food.label else None,
        "description": food.description or None,
        "shelf_life_days_opened": _int_or_none(extras.get(FOOD_EXTRA_OPENED)),
        "shelf_life_days_unopened": _int_or_none(extras.get(FOOD_EXTRA_UNOPENED)),
        "in_pantry": in_pantry,
    }
    if match is not None:
        result["match"] = match
    return result


def _int_or_none(value: Any) -> int | None:
    try:
        return int(value) if value not in (None, "") else None
    except TypeError, ValueError:
        return None


# ---------------------------------------------------------------------- search


def search_foods_impl(ctx: McpContext, query: str | None = None, limit: int = 20) -> dict[str, Any]:
    if query is not None and not isinstance(query, str):
        raise McpToolError("query must be text")
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= MAX_RESULTS:
        raise McpToolError(f"limit must be a whole number from 1 to {MAX_RESULTS}")

    foods = _all_foods(ctx)
    pantry = _pantry_names_by_food(ctx)
    wanted = _norm(query or "")

    ranked: list[tuple[IngredientFood, str | None]]
    if not wanted:
        ranked = sorted(((food, None) for food in foods), key=lambda row: _norm(row[0].name))
    else:
        matches = [(food, match) for food in foods if (match := _match(food, wanted)) is not None]
        # best match first; then foods already in the pantry, then the shortest (most generic) name
        ranked = [
            (food, match)
            for food, match in sorted(
                matches,
                key=lambda row: (_RANK[row[1]], str(row[0].id) not in pantry, len(row[0].name), _norm(row[0].name)),
            )
        ]

    return {
        "items": [_food_dict(food, pantry.get(str(food.id), []), match) for food, match in ranked[:limit]],
        "total": len(ranked),
    }


# ---------------------------------------------------------------------- create


class FoodCreateIn(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    name: FoodOrUnitName
    plural_name: FoodOrUnitName | None = None
    aliases: list[FoodOrUnitName] = Field(default_factory=list, max_length=MAX_ALIASES)
    label: ShortText | None = None
    description: ShortText | None = None
    shelf_life_days_opened: int | None = Field(default=None, ge=0, le=MAX_SHELF_LIFE_DAYS)
    shelf_life_days_unopened: int | None = Field(default=None, ge=0, le=MAX_SHELF_LIFE_DAYS)

    @field_validator("name", "plural_name", "label", "description", mode="after")
    @classmethod
    def _strip(cls, value: str | None) -> str | None:
        return value.strip() if value is not None else None


def _existing_for(foods: list[IngredientFood], names: list[str]) -> dict[str, IngredientFood]:
    """For each normalized name, the existing food it would collide with (name, plural, alias or a simple
    singular/plural of one): the same lookup recipes use to link a food."""
    by_name: dict[str, IngredientFood] = {}
    for food in foods:
        for name in _names(food):
            by_name.setdefault(name, food)
    found: dict[str, IngredientFood] = {}
    for name in names:
        for variant in (name, *food_name_variants(name)):
            if variant in by_name:
                found[name] = by_name[variant]
                break
    return found


def create_food_impl(ctx: McpContext, fields: dict[str, Any]) -> dict[str, Any]:
    try:
        data = FoodCreateIn.model_validate(fields)
    except ValidationError as e:
        raise to_tool_error(e) from e

    foods = _all_foods(ctx)
    pantry = _pantry_names_by_food(ctx)

    # the food itself already exists: nothing to create, hand it back
    same = _existing_for(foods, [_norm(data.name)]).get(_norm(data.name))
    if same is not None:
        return {"food": _food_dict(same, pantry.get(str(same.id), [])), "already_existed": True}

    # every other name must be free too, or recipes would link it to two foods
    others = [_norm(name) for name in [data.plural_name or "", *data.aliases] if _norm(name)]
    if clashes := _existing_for(foods, others):
        listed = ", ".join(f"{name!r} is already {food.name!r}" for name, food in clashes.items())
        raise McpToolError(f"nothing created: {listed}; leave those names out or use that food")

    label_id = None
    if data.label:
        label = ctx.repos.group_multi_purpose_labels.get_one(data.label, "name", any_case=True)
        if label is None:
            known = sorted(
                lbl.name
                for lbl in ctx.repos.group_multi_purpose_labels.page_all(PaginationQuery(page=1, per_page=-1)).items
            )
            raise McpToolError(f"unknown label {data.label!r}; labels: {', '.join(known) or 'none'}")
        label_id = label.id

    extras = {
        key: str(value)
        for key, value in (
            (FOOD_EXTRA_OPENED, data.shelf_life_days_opened),
            (FOOD_EXTRA_UNOPENED, data.shelf_life_days_unopened),
        )
        if value is not None
    }
    aliases: list[str] = []
    for alias in data.aliases:
        if _norm(alias) not in {_norm(a) for a in aliases} and _norm(alias) != _norm(data.name):
            aliases.append(alias.strip())

    created = ctx.repos.ingredient_foods.create(
        SaveIngredientFood(
            name=data.name,
            plural_name=data.plural_name,
            description=data.description or "",
            label_id=label_id,
            aliases=[CreateIngredientFoodAlias(name=alias) for alias in aliases],
            extras=extras,
            group_id=ctx.user.group_id,
        )
    )
    food = ctx.repos.ingredient_foods.get_one(created.id) or created
    return {"food": _food_dict(food, []), "already_existed": False}


# ---------------------------------------------------------------------- tools


@mcp_server.tool()
@require_scope("recipes:read")
async def search_foods(query: str | None = None, limit: int = 20) -> dict[str, Any]:
    """Look up the group's foods: the ingredient names that recipes, the pantry and shopping lists link
    through. A recipe ingredient only counts as "in the pantry" (get_recipe's in_pantry) when it uses the
    very food the pantry item uses, so search before writing a recipe and reuse the name found here.
    Matching ignores case and accents and looks at the name, plural name and aliases: `match` is "exact"
    (also a simple singular/plural), "word" (the food's name is a word of the query: "champignon de
    paris" finds "champignon"), "prefix" or "contains". Best match first, then foods in the pantry.
    Without `query`, every food by name. `limit` 1-100 (default 20).
    Returns {items: [{id, name, plural_name, aliases, label, description, shelf_life_days_opened,
    shelf_life_days_unopened, in_pantry (names of this household's pantry items of that food), match}],
    total}."""
    return await run_in_context(search_foods_impl, query, limit)


@mcp_server.tool()
@require_scope("recipes:write")
async def create_food(
    name: str,
    plural_name: str | None = None,
    aliases: list[str] | None = None,
    label: str | None = None,
    description: str | None = None,
    shelf_life_days_opened: int | None = None,
    shelf_life_days_unopened: int | None = None,
) -> dict[str, Any]:
    """Add a food to the group, for an ingredient search_foods doesn't find. Use a simple singular name
    without preparation ("oignon", not "oignons hachés"), in the household's language. `aliases` are other
    names that should link to it ("champignon de Paris" for "champignon"). `label` is an existing label
    name (the shopping list aisle, e.g. "Légumes"); an unknown one is refused with the list of labels.
    Shelf lives (days, 0-3650) feed the pantry's freshness estimates.
    If the name (or its simple singular/plural, or an alias) is already a food, nothing is created and
    that food comes back with `already_existed: true`; a plural name or alias already used by another
    food is refused. create_recipe links an ingredient to a food by the same name rules, so afterwards
    write the ingredient's food exactly as this name.
    Returns {food (as in search_foods), already_existed}."""
    fields: dict[str, Any] = {"name": name}
    for key, value in (
        ("plural_name", plural_name),
        ("aliases", aliases),
        ("label", label),
        ("description", description),
        ("shelf_life_days_opened", shelf_life_days_opened),
        ("shelf_life_days_unopened", shelf_life_days_unopened),
    ):
        if value is not None:
            fields[key] = value
    return await run_in_context(create_food_impl, fields)


__all__ = ["create_food", "search_foods"]
