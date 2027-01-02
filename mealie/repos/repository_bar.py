from pydantic import BaseModel

from mealie.db.models._model_base import SqlAlchemyBase
from mealie.db.models.household.bar import BarBottle, BarCocktail
from mealie.schema._mealie import MealieModel
from mealie.schema.household.bar import BarBottleOut, BarCocktailRecord
from mealie.services.claude_context.text_limits import normalise_source_url

from .repository_generic import HouseholdRepositoryGeneric


class _BarRepository[Schema: MealieModel, Model: SqlAlchemyBase](HouseholdRepositoryGeneric[Schema, Model]):
    def create(self, data: Schema | BaseModel | dict) -> Schema:
        """Creates a row in this repository's own household, whatever ids the caller passed."""
        values = dict(data) if isinstance(data, dict) else data.model_dump()
        if self.group_id is not None:
            values["group_id"] = self.group_id
        if self.household_id is not None:
            values["household_id"] = self.household_id
        return super().create(values)


class RepositoryBarBottles(_BarRepository[BarBottleOut, BarBottle]):
    def ordered(self) -> list[BarBottleOut]:
        """By kind, then name. Sorted in Python: SQLite only folds the case of ASCII letters."""
        return sorted(self.get_all(limit=-1), key=lambda bottle: (bottle.kind.casefold(), bottle.name.casefold()))


class RepositoryBarCocktails(_BarRepository[BarCocktailRecord, BarCocktail]):
    def ordered(self) -> list[BarCocktailRecord]:
        return sorted(self.get_all(limit=-1), key=lambda cocktail: cocktail.name.casefold())

    def by_source_url(self, url: str) -> BarCocktailRecord | None:
        """The cocktail imported from this page, if any (the fragment and a trailing "/" don't matter)."""
        target = normalise_source_url(url)
        return next((c for c in self.ordered() if c.source_url and normalise_source_url(c.source_url) == target), None)
