"""The TRMNL "Ce soir" screen data: which meal is tonight, what to buy, what is at home."""

import base64
from datetime import UTC, date, datetime, timedelta
from io import BytesIO
from typing import Any

import pytest
from PIL import Image

from mealie.schema.household.group_shopping_list import ShoppingListItemCreate, ShoppingListSave
from mealie.schema.household.pantry import PantryItemCreate, PantryItemOut, PantryLocation
from mealie.schema.household.recipe_feedback import FeedbackVerdict, RecipeFeedbackCreate
from mealie.schema.household.trmnl import TrmnlState, TrmnlToBuy
from mealie.schema.labels.multi_purpose_label import MultiPurposeLabelSave
from mealie.schema.meal_plan.new_meal import PlanEntryType, ReadPlanEntry, SavePlanEntry
from mealie.schema.recipe.recipe import Recipe
from mealie.schema.recipe.recipe_ingredient import (
    CreateIngredientFoodSubstitution,
    IngredientFood,
    IngredientUnit,
    RecipeIngredient,
    SaveIngredientFood,
    SaveIngredientUnit,
)
from mealie.schema.user.user import PrivateUser
from mealie.services.claude_context.trmnl_service import TrmnlTonightService
from tests.utils.factories import random_string
from tests.utils.fixture_schemas import TestUser

TODAY = date(2026, 11, 11)
NOW = datetime(2026, 11, 11, 16, 0, tzinfo=UTC)


def _tonight(user: TestUser, now: datetime = NOW):
    private_user = user.repos.users.get_one(user.user_id)
    household = user.repos.households.get_one(user.household_id)
    assert isinstance(private_user, PrivateUser) and household is not None
    user.repos.session.expire_all()
    return TrmnlTonightService(user.repos, private_user, household).tonight(today=now.date(), now=now)


def _food(user: TestUser, name: str | None = None, **extra: Any) -> IngredientFood:
    return user.repos.ingredient_foods.create(
        SaveIngredientFood(name=name or random_string(10), group_id=user.group_id, **extra)
    )


def _recipe(user: TestUser, lines: list[RecipeIngredient] | None = None, **extra: Any) -> Recipe:
    return user.repos.recipes.create(
        Recipe(
            name=extra.pop("name", random_string(10)),
            user_id=user.user_id,
            group_id=user.group_id,
            household_id=user.household_id,
            recipe_ingredient=lines or [],
            **extra,
        )
    )


def _plan(
    user: TestUser,
    recipe: Recipe | None = None,
    entry_type: PlanEntryType = PlanEntryType.dinner,
    title: str = "",
    scale: float = 1.0,
    day: date = TODAY,
) -> ReadPlanEntry:
    return user.repos.meals.create(
        SavePlanEntry(
            date=day,
            entry_type=entry_type,
            title=title,
            recipe_id=recipe.id if recipe else None,
            recipe_scale=scale,
            group_id=user.group_id,
            user_id=user.user_id,
        )
    )


def _item(user: TestUser, name: str, food: IngredientFood | None = None, **extra: Any) -> PantryItemOut:
    return user.repos.pantry_items.create(PantryItemCreate(name=name, food_id=food.id if food else None, **extra))


@pytest.fixture
def user(unique_user_fn_scoped: TestUser) -> TestUser:
    """A fresh household per test: the screen reads the whole day's plan and pantry."""
    return unique_user_fn_scoped


# ------------------------------------------------------------------ picking tonight


def test_nothing_planned_lists_use_soon(user: TestUser):
    _item(user, "Épinards", quantity=1, use_by=TODAY + timedelta(days=1))
    _item(user, "Riz", quantity=1, use_by=TODAY + timedelta(days=30))

    out = _tonight(user)

    assert out.state == TrmnlState.nothing_planned
    assert out.recipe is None
    assert [u.name for u in out.use_soon] == ["Épinards"]
    assert out.use_soon[0].when == "1 j"
    assert out.kicker == "AUJOURD'HUI · MERCREDI 11 NOV."
    assert out.generated_at == "16:00"


def test_use_soon_worst_first(user: TestUser):
    _item(user, "Yaourt", quantity=1, use_by=TODAY + timedelta(days=2))
    _item(user, "Crème", quantity=1, use_by=TODAY - timedelta(days=1))

    out = _tonight(user)

    assert [(u.name, u.when) for u in out.use_soon] == [("Crème", "dépassé"), ("Yaourt", "2 j")]


def test_nothing_planned_shows_only_what_expires_within_two_weeks(user: TestUser):
    _item(user, "Pâtes", quantity=1)  # cupboard, no date: not shown
    _item(user, "Riz", quantity=1, use_by=TODAY + timedelta(days=60))  # far off: not shown
    _item(user, "Petits pois", quantity=1, location=PantryLocation.freezer, use_by=TODAY + timedelta(days=14))
    _item(user, "Lait", quantity=1, location=PantryLocation.fridge, use_by=TODAY + timedelta(days=5))
    _item(user, "Crème", quantity=1, location=PantryLocation.fridge, use_by=TODAY - timedelta(days=1))

    out = _tonight(user)

    # Crème is urgent: under "À finir vite" only, not again under its place
    assert [(u.name, u.place) for u in out.use_soon] == [("Crème", "Frigo")]
    assert [(p.name, p.count, p.items) for p in out.places] == [
        ("Frigo", 1, ["Lait"]),
        ("Congélateur", 1, ["Petits pois"]),
    ]
    assert [line.when for p in out.places for g in p.groups for line in g.items] == ["5 j", "14 j"]


def test_estimated_dates_count_too(user: TestUser):
    jambon = _food(user, "Jambon", extras={"shelf_life_days_unopened": "10"})
    conserve = _food(user, "Conserve", extras={"shelf_life_days_unopened": "700"})
    _item(user, "Jambon", jambon, quantity=1, location=PantryLocation.fridge, bought_on=TODAY - timedelta(days=2))
    _item(user, "Conserve", conserve, quantity=1, bought_on=TODAY)

    (fridge,) = _tonight(user).places

    assert [(line.name, line.when) for g in fridge.groups for line in g.items] == [("Jambon", "8 j")]


def test_items_without_quantity_are_not_shown(user: TestUser):
    _item(user, "Farine", use_by=TODAY + timedelta(days=5))  # a staple kept without a quantity
    _item(user, "Sucre", quantity=1, use_by=TODAY + timedelta(days=5))
    _item(user, "Crème", location=PantryLocation.fridge, use_by=TODAY - timedelta(days=1))

    out = _tonight(user)

    assert [(p.name, p.count, p.items) for p in out.places] == [("Placard", 1, ["Sucre"])]
    assert out.use_soon == []


def test_places_group_by_kind_of_food_with_quantities(user: TestUser):
    g = _unit(user, "gramme", "g")
    label = user.repos.group_multi_purpose_labels.create(
        MultiPurposeLabelSave(name="Épicerie sucrée", group_id=user.group_id)
    )
    chocolat = _food(user, "Chocolat noir", label_id=label.id)
    soon = TODAY + timedelta(days=10)
    _item(user, "Riz", quantity=1000, unit_id=g.id, use_by=soon)
    _item(user, "Sel", quantity=500, unit_id=g.id, use_by=soon)
    _item(user, "Pâtes", quantity=500, unit_id=g.id, use_by=TODAY + timedelta(days=12))
    _item(user, "Pâtes", quantity=250, unit_id=g.id, use_by=TODAY + timedelta(days=9))  # merged, soonest date
    _item(user, "Tablette", chocolat, quantity=2, use_by=soon)
    _item(user, "Bidule", quantity=1, use_by=soon)

    (cupboard,) = _tonight(user).places

    assert cupboard.count == 5
    assert [(g.name, [(i.name, i.quantity, i.when) for i in g.items]) for g in cupboard.groups] == [
        ("Féculents", [("Pâtes", "750 g", "9 j"), ("Riz", "1000 g", "10 j")]),
        ("Assaisonner", [("Sel", "500 g", "10 j")]),
        ("Épicerie sucrée", [("Tablette", "2", "10 j")]),
        ("Autres", [("Bidule", "1", "10 j")]),
    ]


def test_places_only_when_nothing_planned(user: TestUser):
    _item(user, "Lait", location=PantryLocation.fridge)
    _plan(user, _recipe(user))

    assert _tonight(user).places == []


def test_lunch_past_shows_dinner(user: TestUser):
    _plan(user, _recipe(user), PlanEntryType.lunch)
    _plan(user, None, PlanEntryType.dinner, title="Pizza")

    out = _tonight(user)

    assert out.state == TrmnlState.no_recipe
    assert out.recipe is not None and out.recipe.name == "Pizza"


def test_two_dinners_recipe_wins(user: TestUser):
    _plan(user, None, title="Restes")
    recipe = _recipe(user)
    _plan(user, recipe)

    out = _tonight(user)

    assert out.state == TrmnlState.planned
    assert out.recipe is not None and out.recipe.name == recipe.name


def test_past_days_and_beyond_a_week_ignored(user: TestUser):
    _plan(user, _recipe(user), day=TODAY - timedelta(days=1))
    _plan(user, _recipe(user), day=TODAY + timedelta(days=7))

    assert _tonight(user).state == TrmnlState.nothing_planned


def test_cooked_entry_skipped(user: TestUser):
    entry = _plan(user, None, title="Soupe")
    user.repos.meals.patch(entry.id, {"cooked_at": NOW})

    assert _tonight(user).state == TrmnlState.nothing_planned


def test_dessert_ignored(user: TestUser):
    _plan(user, _recipe(user), PlanEntryType.dessert)

    assert _tonight(user).state == TrmnlState.nothing_planned


def test_planned_facts_and_kicker(user: TestUser):
    recipe = _recipe(user, total_time_seconds=2100, recipe_servings=4)
    user.repos.recipe_feedback.create(
        {
            **RecipeFeedbackCreate(
                recipe_id=recipe.id, verdict=FeedbackVerdict.loved, made_on=date(2026, 10, 1)
            ).model_dump(),
            "user_id": user.user_id,
        }
    )
    _plan(user, recipe)

    out = _tonight(user)

    assert out.recipe is not None
    assert out.recipe.facts == "35 min · 4 portions · ♥ adoré la dernière fois"
    assert out.kicker.startswith("CE SOIR · ")


def test_planned_servings_follow_scale(user: TestUser):
    _plan(user, _recipe(user, recipe_servings=2), scale=2)

    out = _tonight(user)

    assert out.recipe is not None and out.recipe.facts == "4 portions"


def test_image_url_only_with_image(user: TestUser):
    _plan(user, _recipe(user))
    out = _tonight(user)
    assert out.recipe is not None and out.recipe.image_url is None


def test_image_url_is_the_photo_itself(user: TestUser):
    recipe = _recipe(user, image="abc")
    assert recipe.id is not None
    images = Recipe.directory_from_id(recipe.id).joinpath("images")
    images.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (2000, 1000), "orange").save(images.joinpath("min-original.webp"), "WEBP")
    _plan(user, recipe)

    out = _tonight(user)

    assert out.recipe is not None and out.recipe.image_url is not None
    prefix = "data:image/jpeg;base64,"
    assert out.recipe.image_url.startswith(prefix)
    with Image.open(BytesIO(base64.b64decode(out.recipe.image_url.removeprefix(prefix)))) as photo:
        assert photo.format == "JPEG"
        assert photo.mode == "L"
        assert photo.size == (560, 280)


def test_image_url_none_when_the_photo_file_is_missing(user: TestUser):
    _plan(user, _recipe(user, image="abc"))
    out = _tonight(user)
    assert out.recipe is not None and out.recipe.image_url is None


# ------------------------------------------------------------------ what to buy, what is at home


def _unit(user: TestUser, name: str, abbreviation: str = "") -> IngredientUnit:
    return user.repos.ingredient_units.create(
        SaveIngredientUnit(
            name=name, abbreviation=abbreviation, use_abbreviation=bool(abbreviation), group_id=user.group_id
        )
    )


def _line(
    food: IngredientFood | None, quantity: float | None = None, unit: IngredientUnit | None = None, note: str = ""
) -> RecipeIngredient:
    return RecipeIngredient(food=food, quantity=quantity, unit=unit, note=note)


def _dinner(user: TestUser, lines: list[RecipeIngredient], scale: float = 1.0) -> Recipe:
    recipe = _recipe(user, lines)
    _plan(user, recipe, scale=scale)
    return recipe


def test_every_unjudged_ingredient_is_named(user: TestUser):
    """The screen lists what to check by name instead of only counting it: "+ 5 à vérifier" hid the ingredients."""
    ml, litre, tbsp = _unit(user, "millilitre", "ml"), _unit(user, "litre", "l"), _unit(user, "c. à soupe")
    oignon, bouillon, huile, orzo = (_food(user, n) for n in ("Oignon", "Bouillon de légumes", "Huile d'olive", "Orzo"))
    _item(user, "Oignon", oignon)
    _item(user, "Bouillon de légumes", bouillon)
    _item(user, "Huile d'olive", huile, quantity=1, unit_id=litre.id)
    _dinner(user, [_line(orzo, 200), _line(oignon, 1), _line(bouillon, 600, ml), _line(huile, 1, tbsp)])

    out = _tonight(user)

    assert [b.name for b in out.to_buy] == ["Orzo"]
    assert {c.name: c.left for c in out.to_check} == {
        "Oignon": "à la maison, quantité ?",
        "Bouillon de légumes": "à la maison, quantité ?",
        "Huile d'olive": "reste 1 l",
    }
    assert out.to_check_count == 3 and out.at_home == []


def test_missing_food_to_buy(user: TestUser):
    ml = _unit(user, "millilitre", "ml")
    coco = _food(user, "Lait de coco")
    _dinner(user, [_line(coco, 400, ml)])

    out = _tonight(user)

    assert out.to_buy == [TrmnlToBuy(name="Lait de coco", quantity="400 ml", type="Conserves")]
    assert out.at_home == [] and out.to_check_count == 0 and out.ingredient_count == 1


def test_enough_at_home(user: TestUser):
    ml = _unit(user, "millilitre", "ml")
    coco = _food(user, "Lait de coco")
    _item(user, "Lait de coco", coco, quantity=500, unit_id=ml.id)
    _dinner(user, [_line(coco, 400, ml)])

    out = _tonight(user)

    assert out.to_buy == []
    assert [a.name for a in out.at_home] == ["Lait de coco"]
    assert out.ingredient_count == 1 and out.to_check_count == 0


def test_short_shows_left(user: TestUser):
    ml = _unit(user, "millilitre", "ml")
    coco = _food(user, "Lait de coco")
    _item(user, "Lait de coco", coco, quantity=100, unit_id=ml.id)
    _dinner(user, [_line(coco, 400, ml)])

    out = _tonight(user)

    assert [(b.quantity, b.left) for b in out.to_buy] == [("400 ml", "reste 100 ml")]
    assert out.at_home == []


def test_two_items_add_up(user: TestUser):
    ml = _unit(user, "millilitre", "ml")
    coco = _food(user, "Lait de coco")
    _item(user, "Lait de coco", coco, quantity=200, unit_id=ml.id)
    _item(user, "Lait de coco", coco, quantity=200, unit_id=ml.id)
    _dinner(user, [_line(coco, 400, ml)])

    out = _tonight(user)

    assert out.to_buy == [] and [a.name for a in out.at_home] == ["Lait de coco"]


def test_units_differ_to_check(user: TestUser):
    ml = _unit(user, "millilitre", "ml")
    can = _unit(user, "boîte")
    coco = _food(user, "Lait de coco")
    _item(user, "Lait de coco", coco, quantity=1, unit_id=can.id)
    _dinner(user, [_line(coco, 400, ml)])

    out = _tonight(user)

    # at home, but how much of it the recipe needs can't be told: listed to check, not as at home
    assert out.to_buy == [] and out.at_home == []
    assert [(c.name, c.quantity, c.left) for c in out.to_check] == [("Lait de coco", "400 ml", "reste 1 boîte")]
    assert out.to_check_count == 1


def test_food_without_quantity_in_pantry(user: TestUser):
    """At home, so not to buy; but kept without a quantity, so the screen can't say there is enough: to check."""
    salt = _food(user, "Sel")
    _item(user, "Sel", salt)
    _dinner(user, [_line(salt, 5)])

    out = _tonight(user)

    assert out.to_buy == [] and out.at_home == []
    assert [(c.name, c.left) for c in out.to_check] == [("Sel", "à la maison, quantité ?")]
    assert out.to_check_count == 1 and out.ingredient_count == 1


def test_to_taste_line_is_at_home(user: TestUser):
    """ "Sel au goût" asks for no amount: whatever is at home does, even kept without a quantity."""
    sel, poivre = _food(user, "Sel"), _food(user, "Poivre")
    _item(user, "Sel", sel)
    _item(user, "Poivre", poivre, quantity=1)
    _dinner(user, [_line(sel, note="au goût"), _line(poivre, note="au goût")])

    out = _tonight(user)

    assert out.to_buy == [] and out.to_check == [] and out.to_check_count == 0
    assert [a.name for a in out.at_home] == ["Poivre"]


def test_food_without_quantity_missing(user: TestUser):
    _dinner(user, [_line(_food(user, "Sel"))])

    out = _tonight(user)

    assert out.to_buy == [TrmnlToBuy(name="Sel", quantity=None, type="Assaisonner")]


def test_unparsed_line_to_check(user: TestUser):
    _dinner(user, [_line(None, note="une pincée de bonheur"), _line(None)])

    out = _tonight(user)

    assert out.to_check_count == 1 and out.to_buy == [] and out.ingredient_count == 0
    assert [c.name for c in out.to_check] == ["une pincée de bonheur"]


def test_substitute_counts_at_home(user: TestUser):
    yaourt = _food(user, "Yaourt")
    creme = _food(user, "Crème", substitutions=[CreateIngredientFoodSubstitution(substitute_food_id=yaourt.id)])
    _item(user, "Yaourt grec", yaourt, quantity=30, use_by=TODAY + timedelta(days=1))
    _dinner(user, [_line(creme, 20)])

    out = _tonight(user)

    assert out.to_buy == []
    assert [(a.name, a.use_soon) for a in out.at_home] == [("Yaourt (pour Crème)", True)]


def test_on_list_mark(user: TestUser):
    oignon, ail = _food(user, "Oignon"), _food(user, "Ail")
    shopping_list = user.repos.group_shopping_lists.create(
        ShoppingListSave(name="Courses", group_id=user.group_id, user_id=user.user_id)
    )
    for food, checked in ((oignon, False), (ail, True)):
        user.repos.group_shopping_list_item.create(
            ShoppingListItemCreate(shopping_list_id=shopping_list.id, food_id=food.id, checked=checked, note="")
        )
    _dinner(user, [_line(oignon, 1), _line(ail, 2)])

    out = _tonight(user)

    assert [(b.name, b.on_list) for b in out.to_buy] == [("Oignon", True), ("Ail", False)]


def test_every_row_is_sent(user: TestUser):
    _dinner(user, [_line(_food(user, f"Aliment {i}"), 1) for i in range(10)])

    out = _tonight(user)

    assert len(out.to_buy) == 10 and out.to_buy_more == 0
    assert out.to_buy[0].name == "Aliment 0" and out.ingredient_count == 10


def test_rows_sorted_by_kind_of_food(user: TestUser):
    _dinner(
        user,
        [_line(_food(user, name), 1) for name in ("Farine", "Carotte", "Bidule", "Poulet", "Oignon")],
    )

    out = _tonight(user)

    assert [(b.name, b.type) for b in out.to_buy] == [
        ("Carotte", "Légumes"),
        ("Oignon", "Légumes"),
        ("Poulet", "Viandes"),
        ("Farine", "Pâtisserie"),
        ("Bidule", "Autres"),
    ]


def test_scaled_quantity(user: TestUser):
    ml = _unit(user, "millilitre", "ml")
    _dinner(user, [_line(_food(user, "Lait"), 200, ml)], scale=2)

    assert _tonight(user).to_buy[0].quantity == "400 ml"


def test_same_food_lines_summed(user: TestUser):
    ml = _unit(user, "millilitre", "ml")
    lait = _food(user, "Lait")
    _dinner(user, [_line(lait, 200, ml), _line(lait, 100, ml)])

    out = _tonight(user)

    assert [(b.name, b.quantity) for b in out.to_buy] == [("Lait", "300 ml")]


def test_use_soon_flag(user: TestUser):
    epinards = _food(user, "Épinards")
    _item(user, "Épinards", epinards, quantity=1, use_by=TODAY + timedelta(days=1))
    _dinner(user, [_line(epinards)])

    out = _tonight(user)

    assert [(a.name, a.use_soon) for a in out.at_home] == [("Épinards", True)]


# ------------------------------------------------------------------ review fixes


def test_dinner_done_does_not_fall_back_to_lunch(user: TestUser):
    _plan(user, _recipe(user), PlanEntryType.lunch)
    dinner = _plan(user, None, title="Soupe")
    user.repos.meals.patch(dinner.id, {"cooked_at": NOW})

    assert _tonight(user).state == TrmnlState.nothing_planned


def test_breakfast_done_still_shows_dinner(user: TestUser):
    breakfast = _plan(user, None, PlanEntryType.breakfast, title="Tartines")
    user.repos.meals.patch(breakfast.id, {"cooked_at": NOW})
    _plan(user, None, title="Soupe")

    out = _tonight(user)

    assert out.recipe is not None and out.recipe.name == "Soupe"


def test_substitute_not_enough_is_to_buy(user: TestUser):
    ml = _unit(user, "millilitre", "ml")
    yaourt = _food(user, "Yaourt")
    creme = _food(user, "Crème", substitutions=[CreateIngredientFoodSubstitution(substitute_food_id=yaourt.id)])
    _item(user, "Yaourt", yaourt, quantity=50, unit_id=ml.id)
    _dinner(user, [_line(creme, 400, ml)])

    out = _tonight(user)

    assert [(b.name, b.quantity) for b in out.to_buy] == [("Crème", "400 ml")]
    assert out.at_home == []


def test_substitute_unknown_amount_to_check(user: TestUser):
    ml = _unit(user, "millilitre", "ml")
    yaourt = _food(user, "Yaourt")
    creme = _food(user, "Crème", substitutions=[CreateIngredientFoodSubstitution(substitute_food_id=yaourt.id)])
    _item(user, "Yaourt", yaourt)
    _dinner(user, [_line(creme, 400, ml)])

    out = _tonight(user)

    # at home, but kept without a quantity: not listed, and never "Rien à acheter"
    assert out.to_buy == [] and out.at_home == [] and out.to_check_count == 1
    assert [(c.name, c.left) for c in out.to_check] == [("Crème", "Yaourt à la place ?")]


def test_recipe_without_ingredients_is_to_check(user: TestUser):
    _dinner(user, [])

    out = _tonight(user)

    assert out.to_buy == [] and out.ingredient_count == 0 and out.to_check_count == 1 and out.to_check == []


# ------------------------------------------------------------------ the next meal, not only tonight


def test_lunch_before_its_time_comes_first(user: TestUser):
    _plan(user, None, PlanEntryType.lunch, title="Salade")
    _plan(user, None, title="Soupe")

    out = _tonight(user, now=datetime(2026, 11, 11, 11, 0, tzinfo=UTC))

    assert out.recipe is not None and out.recipe.name == "Salade"
    assert out.kicker == "CE MIDI · MERCREDI 11 NOV."


def test_breakfast_in_the_morning(user: TestUser):
    _plan(user, None, PlanEntryType.breakfast, title="Tartines")

    out = _tonight(user, now=datetime(2026, 11, 11, 7, 0, tzinfo=UTC))

    assert out.kicker == "CE MATIN · MERCREDI 11 NOV."


def test_dinner_cooked_shows_tomorrow(user: TestUser):
    dinner = _plan(user, None, title="Soupe")
    user.repos.meals.patch(dinner.id, {"cooked_at": NOW})
    _plan(user, None, title="Curry", day=TODAY + timedelta(days=1))

    out = _tonight(user)

    assert out.recipe is not None and out.recipe.name == "Curry"
    assert out.kicker == "DEMAIN SOIR · JEUDI 12 NOV."


def test_late_evening_moves_to_tomorrow(user: TestUser):
    _plan(user, None, title="Soupe")
    _plan(user, None, PlanEntryType.lunch, title="Quiche", day=TODAY + timedelta(days=1))

    out = _tonight(user, now=datetime(2026, 11, 11, 21, 30, tzinfo=UTC))

    assert out.recipe is not None and out.recipe.name == "Quiche"
    assert out.kicker == "DEMAIN MIDI · JEUDI 12 NOV."


def test_later_this_week(user: TestUser):
    _plan(user, None, title="Lasagnes", day=TODAY + timedelta(days=3))

    out = _tonight(user)

    assert out.recipe is not None and out.recipe.name == "Lasagnes"
    assert out.kicker == "SAMEDI SOIR · 14 NOV."


def test_earliest_meal_of_a_later_day(user: TestUser):
    _plan(user, None, title="Lasagnes", day=TODAY + timedelta(days=2))
    _plan(user, None, PlanEntryType.lunch, title="Wraps", day=TODAY + timedelta(days=2))

    out = _tonight(user)

    assert out.recipe is not None and out.recipe.name == "Wraps"


def test_dinner_before_side(user: TestUser):
    _plan(user, None, PlanEntryType.side, title="Salade verte")
    _plan(user, None, title="Steak")

    out = _tonight(user)

    assert out.recipe is not None and out.recipe.name == "Steak"


def test_free_text_meal_lists_use_soon(user: TestUser):
    _item(user, "Crème", quantity=1, use_by=TODAY - timedelta(days=1))
    _plan(user, None, title="Pizza chez Marco")

    out = _tonight(user)

    assert out.state == TrmnlState.no_recipe
    assert [(u.name, u.when) for u in out.use_soon] == [("Crème", "dépassé")]
