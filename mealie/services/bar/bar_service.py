from io import BytesIO

from PIL import Image, UnidentifiedImageError
from pydantic import UUID4

from mealie.core.exceptions import NoEntryFound
from mealie.pkgs import cache, img
from mealie.repos.repository_factory import AllRepositories
from mealie.schema.household.bar import (
    BarBottleCreate,
    BarBottleOut,
    BarBottleUpdate,
    BarCocktailCreate,
    BarCocktailOut,
    BarCocktailRecord,
    BarCocktailUpdate,
)
from mealie.services._base_service import BaseService

from .image_service import BottleImageService, CocktailImageService
from .matching import available_keys, match_cocktail


class BadPhotoError(ValueError):
    """The photo isn't a picture Mealie can read. Nothing was changed."""


def check_photo(content: bytes, extension: str) -> str:
    """The extension to store the photo with. Raises `BadPhotoError` when Mealie can't read it."""
    normalized = extension.strip().lower().lstrip(".")
    if f".{normalized}" not in img.IMAGE_EXTENSIONS:
        supported = ", ".join(sorted(ext.lstrip(".") for ext in img.IMAGE_EXTENSIONS))
        raise BadPhotoError(f"Unsupported image file type '{normalized}'. Supported types: {supported}")
    try:
        with Image.open(BytesIO(content)) as photo:
            photo.load()
    except (UnidentifiedImageError, Image.DecompressionBombError, SyntaxError, OSError) as e:
        raise BadPhotoError("The file is not a valid image") from e
    return normalized


class BarService(BaseService):
    """The household's bottles and cocktails.

    Cocktails come back with what is missing, worked out from the bottles and the pantry on every read. The
    pantry is only read here: nothing in the bar changes food data."""

    def __init__(self, repos: AllRepositories):
        super().__init__()
        self.repos = repos

    # ------------------------------------------------------------------ bottles

    def list_bottles(self) -> list[BarBottleOut]:
        return self.repos.bar_bottles.ordered()

    def get_bottle(self, bottle_id: UUID4) -> BarBottleOut:
        bottle = self.repos.bar_bottles.get_one(bottle_id)
        if bottle is None:
            raise NoEntryFound(f"Bottle not found: {bottle_id}")
        return bottle

    def add_bottle(self, data: BarBottleCreate) -> BarBottleOut:
        return self.repos.bar_bottles.create(data)

    def update_bottle(self, bottle_id: UUID4, data: BarBottleUpdate) -> BarBottleOut:
        """Replaces every field; the photo stays."""
        self.get_bottle(bottle_id)
        return self.repos.bar_bottles.update(bottle_id, data)

    def remove_bottle(self, bottle_id: UUID4) -> BarBottleOut:
        self.get_bottle(bottle_id)
        bottle = self.repos.bar_bottles.delete(bottle_id)
        BottleImageService(bottle_id).delete_all_data()
        return bottle

    def set_bottle_image(self, bottle_id: UUID4, content: bytes, extension: str) -> BarBottleOut:
        """Replaces the photo. Raises `BadPhotoError`, keeping the current one, when it can't be read."""
        self.get_bottle(bottle_id)
        normalized = check_photo(content, extension)
        BottleImageService(bottle_id).write_image(content, normalized)
        return self.repos.bar_bottles.update(bottle_id, {"image": cache.new_key()})

    def remove_bottle_image(self, bottle_id: UUID4) -> BarBottleOut:
        self.get_bottle(bottle_id)
        bottle = self.repos.bar_bottles.update(bottle_id, {"image": None})
        BottleImageService(bottle_id).delete_image()
        return bottle

    # ---------------------------------------------------------------- cocktails

    def _with_status(self, records: list[BarCocktailRecord]) -> list[BarCocktailOut]:
        if not records:
            return []
        keys = available_keys(self.repos.bar_bottles.ordered(), self.repos.pantry_items.ordered())
        cocktails = []
        for record in records:
            match = match_cocktail(record.ingredients, keys)
            fields = record.model_dump()
            for ingredient, available in zip(fields["ingredients"], match.available, strict=True):
                ingredient["available"] = available
            cocktails.append(BarCocktailOut(**fields, status=match.status, missing=match.missing))
        return cocktails

    def _record(self, cocktail_id: UUID4) -> BarCocktailRecord:
        record = self.repos.bar_cocktails.get_one(cocktail_id)
        if record is None:
            raise NoEntryFound(f"Cocktail not found: {cocktail_id}")
        return record

    def list_cocktails(self) -> list[BarCocktailOut]:
        return self._with_status(self.repos.bar_cocktails.ordered())

    def get_cocktail(self, cocktail_id: UUID4) -> BarCocktailOut:
        return self._with_status([self._record(cocktail_id)])[0]

    def find_imported(self, url: str) -> BarCocktailOut | None:
        """The cocktail already imported from this page, if any."""
        record = self.repos.bar_cocktails.by_source_url(url)
        return self._with_status([record])[0] if record else None

    def create_cocktail(self, data: BarCocktailCreate) -> BarCocktailOut:
        return self._with_status([self.repos.bar_cocktails.create(data)])[0]

    def update_cocktail(self, cocktail_id: UUID4, data: BarCocktailUpdate) -> BarCocktailOut:
        """Replaces the text and the ingredients; the photo stays."""
        self._record(cocktail_id)
        self.repos.bar_cocktails.update(cocktail_id, data)
        return self.get_cocktail(cocktail_id)

    def delete_cocktail(self, cocktail_id: UUID4) -> BarCocktailOut:
        cocktail = self.get_cocktail(cocktail_id)
        self.repos.bar_cocktails.delete(cocktail_id)
        CocktailImageService(cocktail_id).delete_all_data()
        return cocktail

    # ---------------------------------------------------------- cocktail photos

    def set_image(self, cocktail_id: UUID4, content: bytes, extension: str) -> BarCocktailOut:
        """Replaces the photo. Raises `BadPhotoError`, keeping the current one, when it can't be read."""
        self._record(cocktail_id)
        normalized = check_photo(content, extension)
        CocktailImageService(cocktail_id).write_image(content, normalized)
        return self.mark_image(cocktail_id)

    def mark_image(self, cocktail_id: UUID4) -> BarCocktailOut:
        """Records that a new photo was written, with a new cache key so browsers fetch it."""
        self.repos.bar_cocktails.update(cocktail_id, {"image": cache.new_key()})
        return self.get_cocktail(cocktail_id)

    def remove_image(self, cocktail_id: UUID4) -> BarCocktailOut:
        self._record(cocktail_id)
        self.repos.bar_cocktails.update(cocktail_id, {"image": None})
        CocktailImageService(cocktail_id).delete_image()
        return self.get_cocktail(cocktail_id)
