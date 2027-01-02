"""Which cocktails can be made with what is at home (spec § 4). Pure functions, no database.

Two names match when their `canonical` forms are equal, never because one contains the other: "ginger"
is not "gin"."""

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from mealie.db.models.recipe import IngredientFoodModel
from mealie.schema.household.bar import BarBottleOut, BarIngredientIn, BarIngredientRecord, BottleLevel, CocktailStatus
from mealie.schema.household.pantry import PantryItemOut

from .vocabulary import ALWAYS_AVAILABLE, DESCRIPTORS, PARENTS, SYNONYMS

# "jus de citron", "zeste d'orange", "feuilles de menthe"
_PART_OF = re.compile(r"^(?:jus|zeste|ecorce|quartier|rondelle|tranche|feuille)s? (?:de |d'|d )")
# "lime juice", "orange twist", "mint leaves"
_PART = re.compile(r" (?:juice|zest|peel|twist|wedge|wheel|slice|leaf|leave)s?$")
# what doesn't name the thing: "gin (such as Tanqueray)", "lime juice, freshly squeezed"
_ASIDE = re.compile(r"\s*\([^)]*\)|,.*$")
# "top up with soda", "compléter avec de l'eau gazeuse"
_TOP_UP = re.compile(
    r"^(?:top(?:ped)?(?: up| off)? with|completer (?:avec|de)|allonger (?:avec|de|d')) ?(?:de l'|du |de la )?"
)
_ALTERNATIVES = re.compile(r"\s+(?:or|ou)\s+", re.IGNORECASE)


def _singular(word: str) -> str:
    if len(word) <= 3 or word.endswith("ss"):
        return word
    if word.endswith("ies"):
        return word[:-3] + "y"
    if word.endswith(("ches", "shes", "oes")):
        return word[:-2]
    return word.removesuffix("s")


def _simplified(name: str) -> str:
    thing = _ASIDE.sub("", name).strip() or name
    words = _TOP_UP.sub("", IngredientFoodModel.normalize(thing)).split()
    # a name made only of descriptors ("frais") keeps them
    text = " ".join([word for word in words if word not in DESCRIPTORS] or words)
    shorter = _PART_OF.sub("", text)
    if shorter == text:
        shorter = _PART.sub("", text)
    return " ".join(_singular(word) for word in shorter.split())


_CANONICAL = {_simplified(entry): _simplified(name) for name, others in SYNONYMS.items() for entry in (name, *others)}


def canonical(name: str) -> str:
    """The one spelling shared by every name of the same thing: "Jus de citrons verts" and "lime juice"
    both give "lime"."""
    simplified = _simplified(name)
    return _CANONICAL.get(simplified, simplified)


_PARENTS = {canonical(child): tuple(canonical(parent) for parent in parents) for child, parents in PARENTS.items()}


def _with_ancestors(key: str) -> set[str]:
    found: set[str] = set()
    todo = [key]
    while todo:
        current = todo.pop()
        if current and current not in found:
            found.add(current)
            todo.extend(_PARENTS.get(current, ()))
    return found


def available_keys(bottles: Iterable[BarBottleOut], pantry: Iterable[PantryItemOut]) -> frozenset[str]:
    """Everything at home, as canonical names, including the general things each one can stand in for."""
    names = list(ALWAYS_AVAILABLE)
    for bottle in bottles:
        if bottle.level != BottleLevel.out:
            names += [bottle.kind, bottle.name]
    for item in pantry:
        names.append(item.food.name if item.food is not None else item.name)
    return frozenset(key for name in names for key in _with_ancestors(canonical(name)))


def is_available(ingredient_name: str, keys: frozenset[str]) -> bool:
    """Whether an ingredient is at home; of "rye or bourbon", either one is enough."""
    return any(canonical(part) in keys for part in _ALTERNATIVES.split(ingredient_name))


@dataclass(frozen=True)
class CocktailMatch:
    status: CocktailStatus
    missing: list[str]
    available: list[bool]
    """One per ingredient, garnishes included."""


def match_cocktail(ingredients: Sequence[BarIngredientIn | BarIngredientRecord], keys: frozenset[str]) -> CocktailMatch:
    available = [is_available(ingredient.name, keys) for ingredient in ingredients]
    missing = [i.name for i, there in zip(ingredients, available, strict=True) if not there and not i.optional]
    if all(ingredient.optional for ingredient in ingredients) or len(missing) > 1:
        status = CocktailStatus.missing
    else:
        status = CocktailStatus.almost if missing else CocktailStatus.ready
    return CocktailMatch(status=status, missing=missing, available=available)
