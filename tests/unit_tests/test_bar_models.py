import math

import pytest
import sqlalchemy as sa
from pydantic import ValidationError

from mealie.db.models.household.bar import BarCocktailIngredient
from mealie.repos.all_repositories import get_repositories
from mealie.schema.household.bar import (
    BarBottleCreate,
    BarCocktailCreate,
    BarCocktailUpdate,
    BarIngredientIn,
    BottleLevel,
)
from mealie.schema.household.household import HouseholdCreate
from tests.utils.factories import random_string
from tests.utils.fixture_schemas import TestUser


def _ingredients(*names: str) -> list[BarIngredientIn]:
    return [BarIngredientIn(name=name) for name in names]


def test_bottle_round_trip(unique_user: TestUser):
    created = unique_user.repos.bar_bottles.create(BarBottleCreate(name=" Tanqueray ", kind="gin"))

    fetched = unique_user.repos.bar_bottles.get_one(created.id)
    assert fetched is not None
    assert fetched.name == "Tanqueray"
    assert fetched.level == BottleLevel.full
    assert str(fetched.household_id) == str(unique_user.household_id)
    assert str(fetched.group_id) == str(unique_user.group_id)


def test_bottles_ordered_by_kind_then_name(unique_user_fn_scoped: TestUser):
    repo = unique_user_fn_scoped.repos.bar_bottles
    for name, kind in (("Zacapa", "rhum"), ("tanqueray", "Gin"), ("Beefeater", "gin")):
        repo.create(BarBottleCreate(name=name, kind=kind))

    assert [bottle.name for bottle in repo.ordered()] == ["Beefeater", "tanqueray", "Zacapa"]


def test_cocktail_keeps_ingredient_order(unique_user: TestUser):
    repo = unique_user.repos.bar_cocktails
    created = repo.create(
        BarCocktailCreate(name="Negroni", ingredients=_ingredients("gin", "Campari", "vermouth rouge"))
    )

    repo.session.expire_all()
    fetched = repo.get_one(created.id)
    assert fetched is not None
    assert [i.name for i in fetched.ingredients] == ["gin", "Campari", "vermouth rouge"]


def test_replacing_ingredients_leaves_no_orphans(unique_user: TestUser):
    repo = unique_user.repos.bar_cocktails
    created = repo.create(BarCocktailCreate(name="Negroni", ingredients=_ingredients("gin", "Campari", "vermouth")))

    repo.update(created.id, BarCocktailUpdate(name="Neat", ingredients=_ingredients("gin")))

    rows = repo.session.execute(
        sa.select(BarCocktailIngredient.name).where(BarCocktailIngredient.cocktail_id == created.id)
    ).scalars()
    assert list(rows) == ["gin"]


def test_cocktails_found_by_source_url(unique_user: TestUser):
    repo = unique_user.repos.bar_cocktails
    url = f"https://example.com/{random_string()}"
    created = repo.create(BarCocktailCreate(name="Negroni", source_url=url))

    found = repo.by_source_url(f"{url}/#steps")
    assert found is not None
    assert found.id == created.id
    assert repo.by_source_url(f"{url}?page=2") is None


@pytest.mark.parametrize(
    "build",
    [
        lambda: BarBottleCreate(name="  ", kind="gin"),
        lambda: BarBottleCreate(name="Tanqueray", kind=" "),
        lambda: BarBottleCreate(name="Tanqueray", kind="gin", level="empty"),
        lambda: BarCocktailCreate(name=" "),
        lambda: BarCocktailCreate(name="x", source_url="javascript:alert(1)"),
        lambda: BarCocktailCreate(name="x", instructions="a\x00b"),
        lambda: BarIngredientIn(name=""),
        lambda: BarIngredientIn(name="gin", quantity=0),
        lambda: BarIngredientIn(name="gin", quantity=-1),
        lambda: BarIngredientIn(name="gin", quantity=math.inf),
    ],
)
def test_rejects_bad_input(build):
    with pytest.raises(ValidationError):
        build()


def test_bar_is_scoped_to_household(unique_user: TestUser, h2_user: TestUser):
    bottle = unique_user.repos.bar_bottles.create(BarBottleCreate(name="Tanqueray", kind="gin"))
    cocktail = unique_user.repos.bar_cocktails.create(BarCocktailCreate(name="Negroni"))

    assert h2_user.repos.bar_bottles.get_one(bottle.id) is None
    assert h2_user.repos.bar_cocktails.get_one(cocktail.id) is None
    assert bottle.id not in {b.id for b in h2_user.repos.bar_bottles.ordered()}
    assert cocktail.id not in {c.id for c in h2_user.repos.bar_cocktails.ordered()}


def test_deleting_household_deletes_its_bar(unique_user: TestUser):
    session = unique_user.repos.session
    group_repos = get_repositories(session, group_id=unique_user.group_id, household_id=None)
    household = group_repos.households.create(HouseholdCreate(group_id=unique_user.group_id, name=random_string()))
    repos = get_repositories(session, group_id=unique_user.group_id, household_id=household.id)
    bottle = repos.bar_bottles.create(BarBottleCreate(name="Tanqueray", kind="gin"))
    cocktail = repos.bar_cocktails.create(BarCocktailCreate(name="Negroni", ingredients=_ingredients("gin")))

    group_repos.households.delete(household.id)

    everything = get_repositories(session, group_id=None, household_id=None)
    assert everything.bar_bottles.get_one(bottle.id) is None
    assert everything.bar_cocktails.get_one(cocktail.id) is None
