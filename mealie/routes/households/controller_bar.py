from collections.abc import Iterator
from contextlib import contextmanager
from functools import cached_property

from fastapi import File, Form, HTTPException, Response, status
from pydantic import UUID4

from mealie.core.exceptions import NoEntryFound
from mealie.routes._base.base_controllers import BaseUserController
from mealie.routes._base.controller import controller
from mealie.routes._base.permissions import not_found
from mealie.routes._base.routers import UserAPIRouter
from mealie.schema.household.bar import (
    BarBottleCreate,
    BarBottleOut,
    BarBottleUpdate,
    BarCocktailCreate,
    BarCocktailImport,
    BarCocktailOut,
    BarCocktailUpdate,
)
from mealie.schema.response import ErrorResponse
from mealie.services.bar.bar_service import BadPhotoError, BarService
from mealie.services.bar.cocktail_import import CocktailImportError, import_cocktail

router = UserAPIRouter(prefix="/households/bar", tags=["Households: Bar"])


@contextmanager
def _service_errors() -> Iterator[None]:
    """Map the bar service's exceptions to HTTP errors: missing → 404, unreadable photo or page → 400."""
    try:
        yield
    except NoEntryFound as e:
        raise not_found(str(e)) from e
    except (BadPhotoError, CocktailImportError) as e:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=ErrorResponse.respond(message=str(e))) from e


@controller(router)
class HouseholdBarController(BaseUserController):
    @cached_property
    def service(self) -> BarService:
        return BarService(self.repos)

    @router.get("/bottles", response_model=list[BarBottleOut])
    def get_bottles(self):
        return self.service.list_bottles()

    @router.post("/bottles", response_model=BarBottleOut, status_code=status.HTTP_201_CREATED)
    def create_bottle(self, data: BarBottleCreate):
        return self.service.add_bottle(data)

    @router.get("/bottles/{bottle_id}", response_model=BarBottleOut)
    def get_bottle(self, bottle_id: UUID4):
        with _service_errors():
            return self.service.get_bottle(bottle_id)

    @router.put("/bottles/{bottle_id}", response_model=BarBottleOut)
    def update_bottle(self, bottle_id: UUID4, data: BarBottleUpdate):
        with _service_errors():
            return self.service.update_bottle(bottle_id, data)

    @router.delete("/bottles/{bottle_id}", response_model=BarBottleOut)
    def delete_bottle(self, bottle_id: UUID4):
        with _service_errors():
            return self.service.remove_bottle(bottle_id)

    @router.put("/bottles/{bottle_id}/image", response_model=BarBottleOut)
    def update_bottle_image(self, bottle_id: UUID4, image: bytes = File(...), extension: str = Form(...)):
        with _service_errors():
            return self.service.set_bottle_image(bottle_id, image, extension)

    @router.delete("/bottles/{bottle_id}/image", response_model=BarBottleOut)
    def delete_bottle_image(self, bottle_id: UUID4):
        with _service_errors():
            return self.service.remove_bottle_image(bottle_id)

    @router.get("/cocktails", response_model=list[BarCocktailOut])
    def get_cocktails(self):
        return self.service.list_cocktails()

    @router.post("/cocktails", response_model=BarCocktailOut, status_code=status.HTTP_201_CREATED)
    def create_cocktail(self, data: BarCocktailCreate):
        return self.service.create_cocktail(data)

    @router.post(
        "/cocktails/import",
        response_model=BarCocktailOut,
        status_code=status.HTTP_201_CREATED,
        responses={status.HTTP_200_OK: {"model": BarCocktailOut, "description": "Already imported from this page"}},
    )
    async def import_cocktail_from_url(self, data: BarCocktailImport, response: Response):
        with _service_errors():
            cocktail, created = await import_cocktail(self.repos, self.translator, data.url)
        if not created:
            response.status_code = status.HTTP_200_OK
        return cocktail

    @router.get("/cocktails/{cocktail_id}", response_model=BarCocktailOut)
    def get_cocktail(self, cocktail_id: UUID4):
        with _service_errors():
            return self.service.get_cocktail(cocktail_id)

    @router.put("/cocktails/{cocktail_id}", response_model=BarCocktailOut)
    def update_cocktail(self, cocktail_id: UUID4, data: BarCocktailUpdate):
        with _service_errors():
            return self.service.update_cocktail(cocktail_id, data)

    @router.delete("/cocktails/{cocktail_id}", response_model=BarCocktailOut)
    def delete_cocktail(self, cocktail_id: UUID4):
        with _service_errors():
            return self.service.delete_cocktail(cocktail_id)

    @router.put("/cocktails/{cocktail_id}/image", response_model=BarCocktailOut)
    def update_cocktail_image(self, cocktail_id: UUID4, image: bytes = File(...), extension: str = Form(...)):
        with _service_errors():
            return self.service.set_image(cocktail_id, image, extension)

    @router.delete("/cocktails/{cocktail_id}/image", response_model=BarCocktailOut)
    def delete_cocktail_image(self, cocktail_id: UUID4):
        with _service_errors():
            return self.service.remove_image(cocktail_id)
