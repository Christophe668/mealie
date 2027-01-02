"""The recipe photo for the TRMNL screen, as a JPEG.

TRMNL's servers render the screen and dither its photos before sending them to the device. They drop Mealie's
webp photo (it shows in TRMNL's browser preview, never on the device), so the screen gets a JPEG instead.
"""

from io import BytesIO

from PIL import Image, ImageOps, UnidentifiedImageError
from pydantic import UUID4

from mealie.schema.recipe.recipe import Recipe

MAX_SIZE = (1040, 780)
"""The TRMNL X screen; the photo only ever fills part of it, so this is plenty."""

SOURCES = ("original.webp", "min-original.webp")


def trmnl_jpeg(recipe_id: UUID4) -> bytes | None:
    """The recipe's photo as a JPEG no bigger than the screen, or None when it has no readable photo."""
    images = Recipe.directory_from_id(recipe_id).joinpath("images")
    for name in SOURCES:
        path = images.joinpath(name)
        if not path.is_file():
            continue
        try:
            with Image.open(path) as source:
                photo = ImageOps.exif_transpose(source).convert("RGB")
        except UnidentifiedImageError, OSError:
            continue
        photo.thumbnail(MAX_SIZE)
        out = BytesIO()
        photo.save(out, "JPEG", quality=85, optimize=True)
        return out.getvalue()
    return None
