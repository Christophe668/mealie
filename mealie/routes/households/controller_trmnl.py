from functools import cached_property

from fastapi import APIRouter, Response
from pydantic import UUID4

from mealie.routes._base.base_controllers import BaseUserController
from mealie.routes._base.controller import controller
from mealie.routes._base.permissions import not_found
from mealie.routes._base.routers import UserAPIRouter
from mealie.schema.household.trmnl import TrmnlTonightOut
from mealie.services.claude_context.trmnl_photo import trmnl_jpeg
from mealie.services.claude_context.trmnl_service import TrmnlTonightService

router = UserAPIRouter(prefix="/households/trmnl", tags=["Households: TRMNL"])

public_router = APIRouter(prefix="/households/trmnl", tags=["Households: TRMNL"])
"""No login: TRMNL's renderer fetches the photo like any <img>, without the token. It shows no more than
/api/media/recipes/ already does, and sits under /tonight so the Cloudflare exception for the screen covers it."""


@controller(router)
class HouseholdTrmnlController(BaseUserController):
    @cached_property
    def service(self) -> TrmnlTonightService:
        return TrmnlTonightService(self.repos, self.user, self.household)

    @router.get("/tonight", response_model=TrmnlTonightOut)
    def tonight(self):
        """Tonight's planned meal and what is missing for it, display-ready for the TRMNL "Ce soir" screen."""
        return self.service.tonight()


@public_router.get("/tonight/photo/{recipe_id}.jpg", response_class=Response)
def tonight_photo(recipe_id: UUID4) -> Response:
    """The recipe's photo as a JPEG, for the TRMNL screen: TRMNL's renderer drops Mealie's webp photos."""
    photo = trmnl_jpeg(recipe_id)
    if photo is None:
        raise not_found()
    return Response(photo, media_type="image/jpeg", headers={"Cache-Control": "public, max-age=86400"})
