import shutil
from abc import ABC, abstractmethod
from pathlib import Path

from pydantic import UUID4

from mealie.pkgs import img
from mealie.services._base_service import BaseService
from mealie.services.recipe.recipe_data_service import RecipeDataService


class BarImageService(RecipeDataService, ABC):
    """The photo of something in the bar, in `{folder}/{id}/images`. Same downloading, sizes and safe
    replacement as a recipe's photo."""

    def __init__(self, item_id: UUID4) -> None:
        # not super().__init__(): it would create a recipe folder for this id
        BaseService.__init__(self)
        self.minifier = img.PillowMinifier(purge=True, logger=self.logger)
        self.dir_data = self.folder.joinpath(str(item_id))
        self.dir_image = self.dir_data.joinpath("images")

    @property
    @abstractmethod
    def folder(self) -> Path: ...

    def write_image(self, file_data: bytes, extension: str, image_dir: Path | None = None) -> Path:
        self.dir_image.mkdir(parents=True, exist_ok=True)
        return super().write_image(file_data, extension, image_dir)

    def delete_all_data(self) -> None:
        # many have no photo, so a missing folder is normal
        shutil.rmtree(self.dir_data, ignore_errors=True)


class CocktailImageService(BarImageService):
    @property
    def folder(self) -> Path:
        return self.directories.COCKTAIL_DATA_DIR


class BottleImageService(BarImageService):
    @property
    def folder(self) -> Path:
        return self.directories.BOTTLE_DATA_DIR
