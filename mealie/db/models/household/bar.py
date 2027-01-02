import datetime
from typing import TYPE_CHECKING

from pydantic import ConfigDict
from sqlalchemy import Boolean, Date, Float, ForeignKey, Integer, String, Text, orm
from sqlalchemy.ext.orderinglist import ordering_list
from sqlalchemy.orm import Mapped, mapped_column

from .._model_base import BaseMixins, SqlAlchemyBase
from .._model_utils.auto_init import auto_init
from .._model_utils.guid import GUID

if TYPE_CHECKING:
    from .household import Household


class BarBottle(SqlAlchemyBase, BaseMixins):
    """A bottle of the household's bar. Kept apart from the pantry and from the group's foods on purpose."""

    __tablename__ = "bar_bottles"

    id: Mapped[GUID] = mapped_column(GUID, primary_key=True, default=GUID.generate)

    group_id: Mapped[GUID] = mapped_column(GUID, ForeignKey("groups.id"), nullable=False, index=True)
    household_id: Mapped[GUID] = mapped_column(GUID, ForeignKey("households.id"), nullable=False, index=True)
    household: Mapped[Household] = orm.relationship("Household", back_populates="bar_bottles")

    name: Mapped[str] = mapped_column(String, nullable=False)
    kind: Mapped[str] = mapped_column(String, nullable=False)
    level: Mapped[str] = mapped_column(String, nullable=False, default="full")
    opened_on: Mapped[datetime.date | None] = mapped_column(Date)
    note: Mapped[str | None] = mapped_column(Text)
    image: Mapped[str | None] = mapped_column(String)
    """Cache key of the photo; null when there is none."""

    model_config = ConfigDict(exclude={"household"})

    @auto_init()
    def __init__(self, **_) -> None:
        pass


class BarCocktailIngredient(SqlAlchemyBase, BaseMixins):
    """One line of a cocktail. The name is plain text: a food link would put gin in the recipe foods."""

    __tablename__ = "bar_cocktail_ingredients"

    id: Mapped[GUID] = mapped_column(GUID, primary_key=True, default=GUID.generate)
    cocktail_id: Mapped[GUID] = mapped_column(
        GUID, ForeignKey("bar_cocktails.id", ondelete="CASCADE"), nullable=False, index=True
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    name: Mapped[str] = mapped_column(String, nullable=False)
    quantity: Mapped[float | None] = mapped_column(Float)
    unit: Mapped[str | None] = mapped_column(String)
    optional: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    @auto_init()
    def __init__(self, **_) -> None:
        pass


class BarCocktail(SqlAlchemyBase, BaseMixins):
    """A cocktail of the household's bar, for one drink. Not a recipe: no recipe feature ever sees it."""

    __tablename__ = "bar_cocktails"

    id: Mapped[GUID] = mapped_column(GUID, primary_key=True, default=GUID.generate)

    group_id: Mapped[GUID] = mapped_column(GUID, ForeignKey("groups.id"), nullable=False, index=True)
    household_id: Mapped[GUID] = mapped_column(GUID, ForeignKey("households.id"), nullable=False, index=True)
    household: Mapped[Household] = orm.relationship("Household", back_populates="bar_cocktails")

    name: Mapped[str] = mapped_column(String, nullable=False)
    glass: Mapped[str | None] = mapped_column(String)
    instructions: Mapped[str | None] = mapped_column(Text)
    note: Mapped[str | None] = mapped_column(Text)
    source_url: Mapped[str | None] = mapped_column(String)
    image: Mapped[str | None] = mapped_column(String)
    """Cache key of the photo; null when there is none."""

    ingredients: Mapped[list[BarCocktailIngredient]] = orm.relationship(
        BarCocktailIngredient,
        cascade="all, delete-orphan",
        order_by=BarCocktailIngredient.position,
        collection_class=ordering_list("position"),
    )

    model_config = ConfigDict(exclude={"household"})

    @auto_init()
    def __init__(self, **_) -> None:
        pass
