import asyncio
from typing import Annotated, Any
from uuid import UUID, uuid4

from pydantic import ValidationError

from mealie.core.exceptions import NoEntryFound
from mealie.core.root_logger import get_logger
from mealie.mcp.auth import require_scope
from mealie.mcp.context import McpContext
from mealie.mcp.errors import McpToolError, not_found
from mealie.mcp.server import mcp_server
from mealie.mcp.tools import _clock, run_in_context
from mealie.mcp.tools._validation import check_keys
from mealie.mcp.tools.pantry import _duplicates
from mealie.mcp.tools.recipe_write import Str, _import_url, _schema, download_image, to_tool_error
from mealie.schema.household.bar import (
    BarBottleCreate,
    BarBottleUpdate,
    BarCocktailCreate,
    BarCocktailOut,
    BarIngredientIn,
)
from mealie.services.bar.bar_service import BadPhotoError, BarService, check_photo
from mealie.services.bar.cocktail_import import CocktailImportError, import_cocktail
from mealie.services.bar.image_service import BarImageService, BottleImageService, CocktailImageService
from mealie.services.bar.line_parser import parse_line

logger = get_logger()

_BOTTLE_KEYS = frozenset(BarBottleCreate.model_fields)
_MAX_BOTTLE_IMAGES = 10
"""In one call: they are all held in memory until every one of them has proved usable."""
_INGREDIENT_KEYS = frozenset(BarIngredientIn.model_fields)
_COCKTAIL_KEYS = frozenset(BarCocktailCreate.model_fields)
_NOTHING_SAVED = "Nothing was saved."


def _parse_id(kind: str, value: Any) -> UUID:
    try:
        return UUID(str(value))
    except ValueError as e:
        raise not_found(kind, str(value)) from e


def _validate[M: (BarBottleCreate, BarBottleUpdate, BarCocktailCreate, BarIngredientIn)](
    model: type[M], fields: dict[str, Any], where: str = ""
) -> M:
    try:
        return model.model_validate(fields)
    except ValidationError as e:
        problems = str(to_tool_error(e))
        raise McpToolError(f"{where}: {problems}" if where else problems) from e


# ---------------------------------------------------------------------- results


def _bottles(service: BarService) -> list[dict[str, Any]]:
    today = _clock.today()
    return [
        {
            "id": str(bottle.id),
            "name": bottle.name,
            "kind": bottle.kind,
            "level": bottle.level.value,
            "opened_on": bottle.opened_on.isoformat() if bottle.opened_on else None,
            "days_since_opened": (today - bottle.opened_on).days if bottle.opened_on else None,
            "note": bottle.note,
            "has_image": bottle.image is not None,
        }
        for bottle in service.list_bottles()
    ]


def _summary(cocktail: BarCocktailOut) -> dict[str, Any]:
    return {
        "id": str(cocktail.id),
        "name": cocktail.name,
        "status": cocktail.status.value,
        "missing": cocktail.missing,
    }


def _details(cocktail: BarCocktailOut) -> dict[str, Any]:
    return _summary(cocktail) | {
        "glass": cocktail.glass,
        "instructions": cocktail.instructions,
        "note": cocktail.note,
        "source_url": cocktail.source_url,
        "has_image": cocktail.image is not None,
        "ingredients": [
            ingredient.model_dump(include={"name", "quantity", "unit", "optional", "available"})
            for ingredient in cocktail.ingredients
        ],
    }


# ---------------------------------------------------------------------- impls


def get_bar_impl(ctx: McpContext) -> dict[str, Any]:
    service = BarService(ctx.repos)
    return {"bottles": _bottles(service), "cocktails": [_summary(c) for c in service.list_cocktails()]}


def _find_cocktail(service: BarService, cocktail_id: Any) -> BarCocktailOut:
    try:
        return service.get_cocktail(_parse_id("cocktail", cocktail_id))
    except NoEntryFound as e:
        raise not_found("cocktail", str(cocktail_id)) from e


def get_cocktail_impl(ctx: McpContext, cocktail_id: Any) -> dict[str, Any]:
    return _details(_find_cocktail(BarService(ctx.repos), cocktail_id))


async def _photo(service: BarImageService, image_url: str) -> tuple[bytes, str]:
    """The picture at a link, downloaded and proved usable, not stored yet."""
    photo = await download_image(service, image_url, _NOTHING_SAVED)
    try:
        check_photo(*photo)
    except BadPhotoError as e:
        raise McpToolError(f"Mealie can't use that photo: {e}. {_NOTHING_SAVED}") from e
    return photo


def _take_image_url(fields: dict[str, Any], where: str) -> str | None:
    """Takes `image_url` out of an entry, since it is not a field of the bottle."""
    url = fields.pop("image_url", None)
    return None if url is None else _import_url(url, field=f"{where}: image_url")


async def _bottle_photos(links: dict[str, str]) -> dict[str, tuple[bytes, str]]:
    """Downloads every picture, by the entry that asked for it. One that can't be used fails them all."""
    if len(links) > _MAX_BOTTLE_IMAGES:
        raise McpToolError(f"At most {_MAX_BOTTLE_IMAGES} images per call; split them. {_NOTHING_SAVED}")

    async def get(where: str, link: str) -> tuple[bytes, str]:
        try:
            return await _photo(BottleImageService(uuid4()), link)
        except McpToolError as e:
            raise McpToolError(f"{where}: {e}") from e

    return dict(zip(links, await asyncio.gather(*(get(*item) for item in links.items())), strict=True))


async def update_bar_bottles_impl(
    ctx: McpContext,
    add: list[dict[str, Any]] | None = None,
    update: list[dict[str, Any]] | None = None,
    remove: list[str] | None = None,
) -> dict[str, Any]:
    service = BarService(ctx.repos)
    current = {bottle.id: bottle for bottle in service.list_bottles()}

    # 1. validate everything; nothing is written unless every entry is valid
    remove_ids = [_parse_id("bottle", bottle_id) for bottle_id in remove or []]
    if repeated := _duplicates(remove_ids):
        raise McpToolError(f"remove: repeated id(s) {', '.join(repeated)}")
    for bottle_id in remove_ids:
        if bottle_id not in current:
            raise not_found("bottle", str(bottle_id))

    updates: dict[UUID, BarBottleUpdate] = {}
    links: dict[str, str] = {}
    imageless: list[UUID] = []
    for n, entry in enumerate(update or []):
        where = f"update[{n}]"
        fields = check_keys(entry, _BOTTLE_KEYS | {"id", "image_url"}, where)
        if "id" not in fields:
            raise McpToolError(f"{where}: missing id")
        bottle_id = _parse_id("bottle", fields.pop("id"))
        if bottle_id in updates:
            raise McpToolError(f"update: repeated id {bottle_id}; put all changes to one bottle in a single entry")
        if bottle_id in remove_ids:
            raise McpToolError(f"{where}: bottle {bottle_id} is also in remove")
        if bottle_id not in current:
            raise not_found("bottle", str(bottle_id))
        if "image_url" in fields and not fields["image_url"]:
            del fields["image_url"]
            imageless.append(bottle_id)
        elif link := _take_image_url(fields, where):
            links[where] = link
        # partial update: fields not given keep their current value
        kept = current[bottle_id].model_dump(include=set(_BOTTLE_KEYS))
        updates[bottle_id] = _validate(BarBottleUpdate, kept | fields, where)

    adds: list[BarBottleCreate] = []
    for n, entry in enumerate(add or []):
        where = f"add[{n}]"
        fields = check_keys(entry, _BOTTLE_KEYS | {"image_url"}, where)
        if link := _take_image_url(fields, where):
            links[where] = link
        adds.append(_validate(BarBottleCreate, fields, where))

    photos = await _bottle_photos(links)

    # 2. apply
    try:
        for bottle_id in remove_ids:
            service.remove_bottle(bottle_id)
        for bottle_id, data in updates.items():
            service.update_bottle(bottle_id, data)
        for bottle_id in imageless:
            service.remove_bottle_image(bottle_id)
    except NoEntryFound as e:  # only when the bottles changed since the validation
        raise McpToolError(str(e)) from e
    added = [service.add_bottle(data) for data in adds]

    targets = {f"update[{n}]": (bottle_id, data.name) for n, (bottle_id, data) in enumerate(updates.items())}
    targets |= {f"add[{n}]": (bottle.id, bottle.name) for n, bottle in enumerate(added)}
    warnings = []
    for where, photo in photos.items():
        bottle_id, name = targets[where]
        try:
            service.set_bottle_image(bottle_id, *photo)
        except Exception:
            logger.exception(f"update_bar_bottles: could not store the photo of bottle {bottle_id}")
            ctx.session.rollback()
            warnings.append(f"{name} was saved, but its photo could not be stored")

    result = {
        "bottles": _bottles(service),
        "added_ids": [str(bottle.id) for bottle in added],
        "updated_ids": [str(bottle_id) for bottle_id in updates],
        "removed_ids": [str(bottle_id) for bottle_id in remove_ids],
    }
    return result | {"warnings": warnings} if warnings else result


def _ingredients(entries: Any) -> list[BarIngredientIn]:
    if not isinstance(entries, list):
        raise McpToolError("ingredients: expected a list")
    parsed = []
    for n, entry in enumerate(entries):
        where = f"ingredients[{n}]"
        if isinstance(entry, str) and entry.strip():
            entry = _parse_text_line(entry, where)
        parsed.append(_validate(BarIngredientIn, check_keys(entry, _INGREDIENT_KEYS, where), where))
    return parsed


def _parse_text_line(line: str, where: str) -> dict[str, Any]:
    try:
        return parse_line(line).model_dump()
    except ValidationError as e:
        raise McpToolError(f"{where}: {to_tool_error(e)}") from e


async def save_cocktail_impl(ctx: McpContext, cocktail_id: Any, sent: dict[str, Any], image_url: Any) -> dict[str, Any]:
    """Check → download the photo → save, so a refused photo leaves everything as it was."""
    service = BarService(ctx.repos)
    existing = _find_cocktail(service, cocktail_id) if cocktail_id is not None else None
    if existing is None and "name" not in sent:
        raise McpToolError("name is needed to create a cocktail; to change one, send its id")
    if "ingredients" in sent:
        sent["ingredients"] = _ingredients(sent["ingredients"])
    kept = existing.model_dump(include=set(_COCKTAIL_KEYS)) if existing else {}
    data = _validate(BarCocktailCreate, kept | sent)

    photo: tuple[bytes, str] | None = None
    if image_url is not None:
        link = _import_url(image_url, field="image_url")
        photo = await _photo(CocktailImageService(existing.id if existing else uuid4()), link)

    saved = service.update_cocktail(existing.id, data) if existing else service.create_cocktail(data)  # type: ignore[arg-type]
    if photo is None:
        return _details(saved)
    try:
        return _details(service.set_image(saved.id, *photo))
    except Exception:
        logger.exception(f"save_cocktail: could not store the photo of cocktail {saved.id}")
        ctx.session.rollback()
        warning = "the cocktail was saved, but its photo could not be stored"
        return _details(service.get_cocktail(saved.id)) | {"warning": warning}


async def import_cocktail_impl(ctx: McpContext, url: str) -> dict[str, Any]:
    try:
        cocktail, created = await import_cocktail(ctx.repos, ctx.translator, url)
    except CocktailImportError as e:
        raise McpToolError(f"{e} {_NOTHING_SAVED}") from e
    return _details(cocktail) | {"already_existed": not created}


def delete_cocktail_impl(ctx: McpContext, cocktail_id: Any) -> dict[str, Any]:
    service = BarService(ctx.repos)
    cocktail = service.delete_cocktail(_find_cocktail(service, cocktail_id).id)
    return {"deleted": {"id": str(cocktail.id), "name": cocktail.name}}


# ---------------------------------------------------------------------- tools

_INGREDIENT = {
    "anyOf": [
        {"type": "string", "description": 'a plain line, e.g. "3 cl gin"'},
        {
            "type": "object",
            "properties": {
                "name": {"type": "string"},
                "quantity": {"type": ["number", "null"]},
                "unit": {"type": ["string", "null"]},
                "optional": {"type": "boolean", "description": "a garnish"},
            },
            "required": ["name"],
        },
    ]
}


@mcp_server.tool()
@require_scope("recipes:read")
async def get_bar() -> dict[str, Any]:
    """Read the household's bar: its bottles of alcohol and its cocktails. Use the bar tools for alcohol and
    cocktails; neither appears in the recipes, the foods or the pantry.
    Returns {bottles: [{id, name (the label), kind (gin, white rum...), level (full|low|out), opened_on,
    days_since_opened, note, has_image}], cocktails: [{id, name, status, missing}]}. status is ready (everything is at
    home), almost (one thing missing) or missing. It counts the bottles that are not out and the pantry, and
    matches names in French and English; `missing` ignores garnishes. Use get_cocktail for the recipe."""
    return await run_in_context(get_bar_impl)


@mcp_server.tool()
@require_scope("recipes:read")
async def get_cocktail(id: str) -> dict[str, Any]:
    """Read one cocktail, by the id get_bar gives. Returns {id, name, status, missing, glass, instructions
    (one step per line), note, source_url, has_image, ingredients: [{name, quantity, unit, optional,
    available}]}. Amounts are for one drink: multiply them for more people. optional marks a garnish."""
    return await run_in_context(get_cocktail_impl, id)


@mcp_server.tool()
@require_scope("pantry:write")
async def update_bar_bottles(
    add: list[dict[str, Any]] | None = None,
    update: list[dict[str, Any]] | None = None,
    remove: list[str] | None = None,
) -> dict[str, Any]:
    """Change the bottles of alcohol in one call: removes, then updates, then adds. Every entry is validated
    first; if any is invalid nothing is written.
    add: [{name, kind, level?, opened_on?, note?, image_url?}]: name is the label ("Tanqueray"), kind is
    what it is ("gin") and is what cocktails are matched on, level is full (default), low or out, opened_on
    is an ISO date, image_url is a direct link to a picture of that exact bottle (jpg, png or webp, up to
    15 MB), best the whole bottle on a light background. Mealie keeps its own copy. At most 10 images per
    call.
    update: [{id, ...any of the same fields}]; fields left out keep their value, null clears opened_on, note
    or image_url. For a finished bottle set level "out" rather than removing it, so it can be bought again.
    remove: [id].
    Returns {bottles (all of them, as get_bar), added_ids, updated_ids, removed_ids}, plus `warnings` naming
    the bottles saved without their photo. Don't repeat a call that succeeded: it would add the bottles
    twice."""
    return await run_in_context(update_bar_bottles_impl, add, update, remove)


@mcp_server.tool()
@require_scope("recipes:write")
async def save_cocktail(
    id: Str = None,
    name: Str = None,
    glass: Str = None,
    ingredients: Annotated[Any, _schema({"type": "array", "items": _INGREDIENT})] = None,
    instructions: Str = None,
    note: Str = None,
    source_url: Str = None,
    image_url: Str = None,
) -> dict[str, Any]:
    """Save a cocktail: without `id` it creates one (name needed), with an `id` from get_bar it changes that
    one. Use this rather than create_recipe for drinks. When changing, a field left out or null keeps its
    value and "" clears a text field.
    ingredients: [{name, quantity?, unit?, optional?}] or plain lines ("3 cl gin"); it replaces the whole
    list, so send every ingredient. Amounts are for one drink. Set optional for a garnish: it never counts
    as missing. Name things plainly ("sweet vermouth", "jus de citron vert") so they match what is at home.
    instructions: plain text, one step per line. image_url: a direct link to a picture of the drink, up to
    15 MB; if it can't be used, nothing is saved.
    Returns the cocktail as get_cocktail does. Don't repeat a save that succeeded: it would create a copy. A
    `warning` means the cocktail was saved without its photo."""
    fields = {
        "name": name,
        "glass": glass,
        "ingredients": ingredients,
        "instructions": instructions,
        "note": note,
        "source_url": source_url,
    }
    sent = {key: value for key, value in fields.items() if value is not None}
    return await run_in_context(save_cocktail_impl, id, sent, image_url)


@mcp_server.tool()
@require_scope("recipes:write")
async def import_cocktail_from_url(
    url: Annotated[Any, _schema({"type": "string", "description": "the cocktail's page, http(s)"}, optional=False)],
) -> dict[str, Any]:
    """Import a cocktail from a web page into the bar, with its photo. Use this rather than
    import_recipe_from_url for drinks. Quantities are divided by the page's servings, so they are for one
    drink. Errors say what went wrong; nothing is saved then.
    Returns the cocktail as get_cocktail does, plus `already_existed`: true when this page was imported
    before, in which case nothing was added. Check the ingredients and correct them with save_cocktail if the
    page was unclear."""
    return await run_in_context(import_cocktail_impl, _import_url(url))


@mcp_server.tool()
@require_scope("recipes:write")
async def delete_cocktail(id: str) -> dict[str, Any]:
    """Delete a cocktail and its photo, by the id get_bar gives. It can't be undone, so confirm with the user
    first. Returns {deleted: {id, name}}."""
    return await run_in_context(delete_cocktail_impl, id)
