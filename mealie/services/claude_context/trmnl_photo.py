"""The recipe photo for the TRMNL screen, written into the screen's data as a small grey JPEG.

TRMNL's servers render the screen in a browser in Germany. Sent a link, they had to fetch the photo themselves:
Cloudflare's "Block outside Belgium" rule can refuse that fetch, and when it got through the screenshot was sometimes
taken before the photo had loaded. A data: URI inside the polled JSON needs no second request.
"""

import base64
from io import BytesIO

from PIL import Image, ImageOps, UnidentifiedImageError
from pydantic import UUID4

from mealie.schema.recipe.recipe import Recipe

MAX_SIZE = (560, 700)
"""The left column of the TRMNL X is about 520 px wide; the template crops the photo to the height it has, so a
portrait photo needs to be tall enough to still fill that width."""

QUALITY = 70
"""Enough for a 16-grey e-ink screen, and keeps a photo around 80 KB once in the data."""

SOURCES = ("min-original.webp", "original.webp")


def trmnl_data_uri(recipe_id: UUID4) -> str | None:
    """The recipe's photo as a `data:image/jpeg;base64,...` URI, or None when it has no readable photo."""
    images = Recipe.directory_from_id(recipe_id).joinpath("images")
    for name in SOURCES:
        path = images.joinpath(name)
        if not path.is_file():
            continue
        try:
            with Image.open(path) as source:
                photo = ImageOps.exif_transpose(source).convert("L")
        except UnidentifiedImageError, OSError:
            continue
        photo.thumbnail(MAX_SIZE)
        out = BytesIO()
        photo.save(out, "JPEG", quality=QUALITY, optimize=True)
        return "data:image/jpeg;base64," + base64.b64encode(out.getvalue()).decode("ascii")
    return None
