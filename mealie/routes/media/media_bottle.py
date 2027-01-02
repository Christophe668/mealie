from fastapi import APIRouter
from pydantic import UUID4
from starlette.responses import FileResponse

from mealie.core.config import get_app_dirs
from mealie.routes._base.permissions import not_found

from .media_recipe import ImageType

router = APIRouter(prefix="/bottles")


@router.get("/{bottle_id}/images/{file_name}")
async def get_bottle_img(bottle_id: UUID4, file_name: ImageType = ImageType.original):
    """A bottle's photo. Like recipe photos it needs no login, since an `<img>` can't send a token."""
    image = get_app_dirs().BOTTLE_DATA_DIR.joinpath(str(bottle_id), "images", file_name.value)

    if image.exists():
        return FileResponse(image, media_type="image/webp")
    raise not_found()
