from uuid import uuid4

import pytest

from mealie.schema.household.bar import BarBottleOut, BarIngredientIn, CocktailStatus
from mealie.schema.household.pantry import PantryItemOut
from mealie.schema.recipe.recipe_ingredient import IngredientFood
from mealie.services.bar.matching import available_keys, canonical, is_available, match_cocktail
from mealie.services.bar.vocabulary import PARENTS, SYNONYMS


def _bottle(name: str, kind: str, level: str = "full") -> BarBottleOut:
    return BarBottleOut(id=uuid4(), group_id=uuid4(), household_id=uuid4(), name=name, kind=kind, level=level)


def _pantry(name: str, food: str | None = None) -> PantryItemOut:
    return PantryItemOut(
        id=uuid4(),
        group_id=uuid4(),
        household_id=uuid4(),
        name=name,
        food=IngredientFood(id=uuid4(), name=food) if food else None,
    )


def _ingredients(*names: str) -> list[BarIngredientIn]:
    return [BarIngredientIn(name=name) for name in names]


@pytest.mark.parametrize(
    "a, b",
    [
        ("rhum", "rum"),
        ("citron vert", "lime"),
        ("citrons verts", "lime"),
        ("jus de citron vert", "lime"),
        ("fresh lime juice", "lime"),
        ("zeste de citron", "lemon"),
        ("sucre", "sugar"),
        ("vermouth rouge", "sweet vermouth"),
        ("Sirop d’érable", "sirop d'erable"),
        ("Gins", "gin"),
        ("blanc d'œuf", "egg white"),
        ("mint leaves", "menthe"),
        ("feuilles de menthe", "mint"),
        ("zeste d’orange", "orange"),
        ("Glaçons", "ice cubes"),
        ("gin (such as Tanqueray)", "gin"),
        ("lime juice, freshly squeezed", "lime"),
        ("Top up with soda", "soda water"),
        ("Compléter avec de l'eau gazeuse", "soda water"),
        ("Allonger de tonic", "tonic water"),
        ("jus de citrons verts pressés", "lime"),
        ("jus d'oranges pressées", "orange"),
        ("le jus de citron vert", "lime"),
        ("un zeste de citron", "lemon"),
        ("le jus d'un citron", "lemon"),
        ("juice of 1 lime", "lime"),
        ("slice of lime", "lime"),
        ("zest of a lemon", "lemon"),
        ("sprig of mint", "menthe"),
        ("un brin de menthe", "mint"),
    ],
)
def test_same_thing(a: str, b: str):
    assert canonical(a) == canonical(b)


@pytest.mark.parametrize(
    "a, b",
    [
        ("ginger", "gin"),
        ("ginger beer", "ginger"),
        ("lemon", "lime"),
        ("crème de cassis", "cream"),
        ("rum", "white rum"),
        ("fraise", "frais"),
    ],
)
def test_different_things(a: str, b: str):
    assert canonical(a) != canonical(b)


@pytest.mark.parametrize(
    "have, pantry, wanted, expected",
    [
        ([("Tanqueray", "gin", "full")], [], "gin", True),
        ([("Campari", "liqueur", "low")], [], "Campari", True),
        ([("Tanqueray", "gin", "out")], [], "gin", False),
        ([("Bulleit", "bourbon", "full")], [], "whiskey", True),
        ([("X", "whiskey", "full")], [], "bourbon", False),
        ([("Cointreau", "triple sec", "full")], [], "orange liqueur", True),
        ([], ["citron"], "lemon juice", True),
        ([], ["sucre"], "simple syrup", True),
        ([], ["gingembre"], "gin", False),
        ([("Bulleit", "bourbon", "full")], [], "rye or bourbon", True),
        ([("Bulleit", "bourbon", "full")], [], "rye ou bourbon", True),
        ([], [], "rye or bourbon", False),
        ([("Tanqueray", "gin", "full")], [], "Gin (London dry or Plymouth)", True),
        ([], [], "ice", True),
        ([], [], "glaçons", True),
    ],
)
def test_is_available(have: list[tuple[str, str, str]], pantry: list[str], wanted: str, expected: bool):
    keys = available_keys([_bottle(*bottle) for bottle in have], [_pantry(name) for name in pantry])
    assert is_available(wanted, keys) is expected


def test_pantry_item_uses_its_food_name():
    assert is_available("lemon", available_keys([], [_pantry("truc", food="citron")]))


@pytest.mark.parametrize(
    "kinds, status, missing",
    [
        (["gin", "Campari", "vermouth rouge"], CocktailStatus.ready, []),
        (["gin", "vermouth rouge"], CocktailStatus.almost, ["Campari"]),
        (["gin"], CocktailStatus.missing, ["Campari", "vermouth rouge"]),
    ],
)
def test_status(kinds: list[str], status: CocktailStatus, missing: list[str]):
    keys = available_keys([_bottle(f"Brand {n}", kind) for n, kind in enumerate(kinds)], [])
    match = match_cocktail(_ingredients("gin", "Campari", "vermouth rouge"), keys)
    assert (match.status, match.missing) == (status, missing)


def test_optional_never_missing():
    ingredients = [*_ingredients("gin"), BarIngredientIn(name="Orange twist", optional=True)]
    match = match_cocktail(ingredients, available_keys([_bottle("Tanqueray", "gin")], []))
    assert (match.status, match.missing, match.available) == (CocktailStatus.ready, [], [True, False])


def test_no_required_ingredients():
    match = match_cocktail([], frozenset())
    assert (match.status, match.missing) == (CocktailStatus.missing, [])


def test_vocabulary_is_consistent():
    groups: dict[str, str] = {}
    for name, others in SYNONYMS.items():
        for entry in (name, *others):
            assert canonical(entry) == canonical(name), entry
            assert groups.setdefault(entry, name) == name, entry

    def climb(name: str, path: tuple[str, ...]) -> None:
        assert name not in path, f"loop: {path}"
        for parent in PARENTS.get(name, ()):
            climb(parent, (*path, name))

    for child, parents in PARENTS.items():
        climb(child, ())
        # the tables are written with canonical names, so a typo here would silently never match
        for entry in (child, *parents):
            assert groups.get(entry) == entry, entry
