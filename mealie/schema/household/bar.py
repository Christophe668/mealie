from datetime import date, datetime
from enum import StrEnum
from typing import Annotated, Any

from pydantic import UUID4, AfterValidator, BeforeValidator, ConfigDict, Field, StringConstraints
from sqlalchemy.orm import selectinload
from sqlalchemy.orm.interfaces import LoaderOption

from mealie.db.models.household.bar import BarCocktail
from mealie.schema._mealie import MealieModel
from mealie.schema._mealie.mealie_model import UpdatedAtField
from mealie.services.claude_context.text_limits import (
    MAX_INGREDIENTS,
    MAX_NAME,
    MAX_QUANTITY,
    MAX_RECIPE_NAME,
    MAX_TEXT,
    MAX_URL,
    printable,
    web_url,
)


def _blank_to_none(value: Any) -> Any:
    return None if isinstance(value, str) and not value.strip() else value


def _text(max_length: int) -> StringConstraints:
    return StringConstraints(strip_whitespace=True, min_length=1, max_length=max_length)


# Input text: trimmed, capped, without control characters. Optional text turns blank into null.
_Name = Annotated[str, _text(MAX_NAME), AfterValidator(printable)]
_CocktailName = Annotated[str, _text(MAX_RECIPE_NAME), AfterValidator(printable)]
_LongText = Annotated[str, _text(MAX_TEXT), AfterValidator(printable)]
_Url = Annotated[str, _text(MAX_URL), AfterValidator(printable), AfterValidator(web_url)]
_OptionalName = Annotated[_Name | None, BeforeValidator(_blank_to_none)]
_OptionalText = Annotated[_LongText | None, BeforeValidator(_blank_to_none)]
_OptionalUrl = Annotated[_Url | None, BeforeValidator(_blank_to_none)]


class BottleLevel(StrEnum):
    full = "full"
    low = "low"
    out = "out"


class CocktailStatus(StrEnum):
    ready = "ready"
    """Everything needed is there."""
    almost = "almost"
    """Exactly one thing is missing."""
    missing = "missing"


class BarBottleCreate(MealieModel):
    name: _Name
    """What the label says: "Tanqueray"."""
    kind: _Name
    """What it is: "gin"."""
    level: BottleLevel = BottleLevel.full
    opened_on: date | None = None
    note: _OptionalText = None


class BarBottleUpdate(BarBottleCreate):
    pass


class BarBottleOut(MealieModel):
    id: UUID4
    group_id: UUID4
    household_id: UUID4
    name: str
    kind: str
    level: BottleLevel
    opened_on: date | None = None
    note: str | None = None
    image: str | None = None
    """Cache key of the photo; null when there is none."""
    created_at: datetime | None = None
    updated_at: datetime | None = UpdatedAtField(None)

    model_config = ConfigDict(from_attributes=True)


class BarIngredientIn(MealieModel):
    name: _Name
    quantity: float | None = Field(default=None, gt=0, le=MAX_QUANTITY)
    """For one drink."""
    unit: _OptionalName = None
    optional: bool = False
    """A garnish: never counts as missing."""


class BarCocktailCreate(MealieModel):
    name: _CocktailName
    glass: _OptionalName = None
    instructions: _OptionalText = None
    """Plain text, one step per line."""
    note: _OptionalText = None
    source_url: _OptionalUrl = None
    ingredients: list[BarIngredientIn] = Field(default_factory=list, max_length=MAX_INGREDIENTS)


class BarCocktailUpdate(BarCocktailCreate):
    pass


class BarIngredientRecord(MealieModel):
    name: str
    quantity: float | None = None
    unit: str | None = None
    optional: bool = False

    model_config = ConfigDict(from_attributes=True)


class BarIngredientOut(BarIngredientRecord):
    available: bool


class BarCocktailRecord(MealieModel):
    """A cocktail as stored, before working out whether it can be made."""

    id: UUID4
    group_id: UUID4
    household_id: UUID4
    name: str
    glass: str | None = None
    instructions: str | None = None
    note: str | None = None
    source_url: str | None = None
    image: str | None = None
    """Cache key of the photo; null when there is none."""
    ingredients: list[BarIngredientRecord] = []
    created_at: datetime | None = None
    updated_at: datetime | None = UpdatedAtField(None)

    model_config = ConfigDict(from_attributes=True)

    @classmethod
    def loader_options(cls) -> list[LoaderOption]:
        return [selectinload(BarCocktail.ingredients)]


class BarCocktailOut(BarCocktailRecord):
    status: CocktailStatus
    missing: list[str]
    """Names of the missing ingredients, garnishes left out."""
    ingredients: list[BarIngredientOut]  # type: ignore[assignment]


class BarCocktailImport(MealieModel):
    url: _Url
