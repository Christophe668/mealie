import contextlib
import json
from datetime import date, timedelta
from typing import Any

import httpx
import pytest
from mcp.server.auth.provider import AccessToken
from sqlalchemy.orm import Session

from mealie.mcp import auth, context
from mealie.mcp.errors import McpToolError
from mealie.mcp.tools import _clock
from mealie.mcp.tools.bar import (
    delete_cocktail,
    get_bar,
    get_cocktail,
    import_cocktail_from_url,
    save_cocktail,
    update_bar_bottles,
)
from mealie.mcp.tools.foods import search_foods
from mealie.mcp.tools.household import get_household_context
from mealie.mcp.tools.pantry import get_pantry
from mealie.mcp.tools.recipes import search_recipes
from mealie.pkgs import safehttp
from mealie.pkgs.safehttp import FetchResult
from mealie.schema.household.bar import BarBottleCreate, BarCocktailCreate, BarIngredientIn, BottleLevel
from mealie.services.bar.bar_service import BarService
from mealie.services.bar.image_service import BottleImageService, CocktailImageService
from mealie.services.scraper import recipe_scraper
from tests.integration_tests.user_household_tests.test_bar_routes import _png
from tests.utils.fixture_schemas import TestUser

SCOPES = ["recipes:read", "recipes:write", "pantry:write"]
TODAY = date(2026, 10, 24)
# fixed, because parallel test runs need the same test names everywhere
UNKNOWN_ID = "00000000-0000-4000-8000-000000000000"
IMAGE_URL = "https://images.example.com/negroni.png"


def _as_user(
    monkeypatch: pytest.MonkeyPatch, session: Session, user: TestUser, scopes: list[str] | None = None
) -> None:
    token = AccessToken(token="t", client_id="c", scopes=scopes or SCOPES, subject=str(user.user_id))
    monkeypatch.setattr(context, "get_access_token", lambda: token)
    monkeypatch.setattr(auth, "get_access_token", lambda: token)
    monkeypatch.setattr(context, "session_factory", lambda: contextlib.nullcontext(session))
    monkeypatch.setattr(_clock, "today", lambda: TODAY)


def _serve_image(monkeypatch: pytest.MonkeyPatch, content: bytes | None, content_type: str = "image/png") -> None:
    async def fake_fetch(url: str, **_: Any) -> FetchResult | None:
        if content is None:
            return None
        return FetchResult(content, 200, url, httpx.Headers({"content-type": content_type}), None)

    monkeypatch.setattr(safehttp, "resilient_fetch", fake_fetch)


def _bottle(user: TestUser, name: str = "Tanqueray", kind: str = "gin", **fields: Any) -> str:
    return str(BarService(user.repos).add_bottle(BarBottleCreate(name=name, kind=kind, **fields)).id)


def _negroni(user: TestUser, **fields: Any) -> str:
    ingredients = [
        BarIngredientIn(name="gin", quantity=3, unit="cl"),
        BarIngredientIn(name="Campari", quantity=3, unit="cl"),
        BarIngredientIn(name="orange twist", optional=True),
    ]
    data = BarCocktailCreate(**{"name": "Negroni", "ingredients": ingredients, **fields})
    return str(BarService(user.repos).create_cocktail(data).id)


@pytest.mark.asyncio
async def test_get_bar_shape(monkeypatch: pytest.MonkeyPatch, session: Session, unique_user_fn_scoped: TestUser):
    user = unique_user_fn_scoped
    bottle_id = _bottle(user, level=BottleLevel.low, opened_on=TODAY - timedelta(days=5), note="Top shelf")
    cocktail_id = _negroni(user)
    _as_user(monkeypatch, session, user)

    assert await get_bar() == {
        "bottles": [
            {
                "id": bottle_id,
                "name": "Tanqueray",
                "kind": "gin",
                "level": "low",
                "opened_on": "2026-10-19",
                "days_since_opened": 5,
                "note": "Top shelf",
                "has_image": False,
            }
        ],
        "cocktails": [{"id": cocktail_id, "name": "Negroni", "status": "almost", "missing": ["Campari"]}],
    }


@pytest.mark.asyncio
async def test_bottle_images(monkeypatch: pytest.MonkeyPatch, session: Session, unique_user_fn_scoped: TestUser):
    user = unique_user_fn_scoped
    bottle_id = _bottle(user, note="Top shelf")
    _as_user(monkeypatch, session, user)
    _serve_image(monkeypatch, _png())

    result = await update_bar_bottles(
        add=[{"name": "Campari", "kind": "bitter", "image_url": IMAGE_URL}, {"name": "Aperol", "kind": "aperitif"}],
        update=[{"id": bottle_id, "image_url": IMAGE_URL}],
    )
    bottles = {bottle["name"]: bottle for bottle in result["bottles"]}
    assert {name: bottle["has_image"] for name, bottle in bottles.items()} == {
        "Aperol": False,
        "Campari": True,
        "Tanqueray": True,
    }
    assert bottles["Tanqueray"]["note"] == "Top shelf"
    assert "warnings" not in result

    kept = await update_bar_bottles(update=[{"id": bottle_id, "level": "low"}])
    assert next(b for b in kept["bottles"] if b["id"] == bottle_id)["has_image"] is True
    cleared = await update_bar_bottles(update=[{"id": bottle_id, "image_url": None}])
    assert next(b for b in cleared["bottles"] if b["id"] == bottle_id)["has_image"] is False


@pytest.mark.asyncio
@pytest.mark.parametrize("content, content_type", [(None, ""), (b"<html>", "text/html"), (_png()[:60], "image/png")])
async def test_bad_bottle_image_saves_nothing(
    monkeypatch: pytest.MonkeyPatch,
    session: Session,
    unique_user_fn_scoped: TestUser,
    content: bytes | None,
    content_type: str,
):
    user = unique_user_fn_scoped
    bottle_id = _bottle(user)
    _as_user(monkeypatch, session, user)
    _serve_image(monkeypatch, content, content_type)
    before = await get_bar()

    with pytest.raises(McpToolError, match=r"update\[0\].*Nothing was saved"):
        await update_bar_bottles(
            add=[{"name": "Campari", "kind": "bitter"}],
            update=[{"id": bottle_id, "level": "out", "image_url": IMAGE_URL}],
        )
    with pytest.raises(McpToolError, match=r"add\[0\].*image_url"):
        await update_bar_bottles(add=[{"name": "Campari", "kind": "bitter", "image_url": "ftp://x"}])

    assert await get_bar() == before


@pytest.mark.asyncio
async def test_bottle_image_limit(monkeypatch: pytest.MonkeyPatch, session: Session, unique_user_fn_scoped: TestUser):
    _as_user(monkeypatch, session, unique_user_fn_scoped)
    _serve_image(monkeypatch, _png())
    add = [{"name": f"Gin {n}", "kind": "gin", "image_url": IMAGE_URL} for n in range(11)]

    with pytest.raises(McpToolError, match="10 images"):
        await update_bar_bottles(add=add)
    assert (await get_bar())["bottles"] == []


@pytest.mark.asyncio
async def test_bottle_kept_when_its_image_cannot_be_stored(
    monkeypatch: pytest.MonkeyPatch, session: Session, unique_user_fn_scoped: TestUser
):
    _as_user(monkeypatch, session, unique_user_fn_scoped)
    _serve_image(monkeypatch, _png())

    def full_disk(*_: Any, **__: Any) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(BottleImageService, "write_image", full_disk)
    result = await update_bar_bottles(add=[{"name": "Campari", "kind": "bitter", "image_url": IMAGE_URL}])

    assert [(b["name"], b["has_image"]) for b in result["bottles"]] == [("Campari", False)]
    assert "Campari" in result["warnings"][0]


@pytest.mark.asyncio
async def test_get_cocktail(monkeypatch: pytest.MonkeyPatch, session: Session, unique_user_fn_scoped: TestUser):
    user = unique_user_fn_scoped
    _bottle(user)
    cocktail_id = _negroni(user, glass="tumbler", instructions="Stir.")
    _as_user(monkeypatch, session, user)

    assert await get_cocktail(cocktail_id) == {
        "id": cocktail_id,
        "name": "Negroni",
        "status": "almost",
        "missing": ["Campari"],
        "glass": "tumbler",
        "instructions": "Stir.",
        "note": None,
        "source_url": None,
        "has_image": False,
        "ingredients": [
            {"name": "gin", "quantity": 3, "unit": "cl", "optional": False, "available": True},
            {"name": "Campari", "quantity": 3, "unit": "cl", "optional": False, "available": False},
            {"name": "orange twist", "quantity": None, "unit": None, "optional": True, "available": False},
        ],
    }


@pytest.mark.asyncio
@pytest.mark.parametrize("cocktail_id", ["nope", UNKNOWN_ID])
async def test_get_cocktail_unknown_id(
    monkeypatch: pytest.MonkeyPatch, session: Session, unique_user_fn_scoped: TestUser, cocktail_id: str
):
    _as_user(monkeypatch, session, unique_user_fn_scoped)
    with pytest.raises(McpToolError, match="cocktail not found"):
        await get_cocktail(cocktail_id)


@pytest.mark.asyncio
async def test_update_bottles_add_update_remove(
    monkeypatch: pytest.MonkeyPatch, session: Session, unique_user_fn_scoped: TestUser
):
    user = unique_user_fn_scoped
    gin = _bottle(user, note="Top shelf")
    rum = _bottle(user, "Havana Club 3", "white rum")
    _as_user(monkeypatch, session, user)

    result = await update_bar_bottles(
        add=[{"name": "Campari", "kind": "campari", "opened_on": "2026-10-20"}],
        update=[{"id": gin, "level": "out"}],
        remove=[rum],
    )

    assert result["updated_ids"] == [gin]
    assert result["removed_ids"] == [rum]
    bottles = {b["id"]: b for b in result["bottles"]}
    assert set(bottles) == {gin, *result["added_ids"]}
    assert bottles[gin]["level"] == "out"
    assert bottles[gin]["note"] == "Top shelf"
    assert bottles[result["added_ids"][0]]["days_since_opened"] == 4


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "bad, message",
    [
        ({"add": [{"name": "Gin", "kind": "gin", "brand": "x"}]}, "unknown key"),
        ({"add": [{"name": "Gin"}]}, "kind"),
        ({"add": [{"name": "Gin", "kind": "gin", "level": "half"}]}, "level"),
        ({"update": [{"level": "low"}]}, "missing id"),
        ({"update": [{"id": UNKNOWN_ID, "level": "low"}]}, "bottle not found"),
        ({"update": [{"id": "GIN", "level": "low"}, {"id": "GIN", "note": "x"}]}, "repeated id"),
        ({"update": [{"id": "GIN", "level": "low"}], "remove": ["GIN"]}, "also in remove"),
        ({"remove": ["RUM", "RUM"]}, "repeated id"),
        ({"remove": [UNKNOWN_ID]}, "bottle not found"),
    ],
)
async def test_update_bottles_writes_nothing_when_one_entry_is_bad(
    monkeypatch: pytest.MonkeyPatch,
    session: Session,
    unique_user_fn_scoped: TestUser,
    bad: dict[str, list[Any]],
    message: str,
):
    user = unique_user_fn_scoped
    ids = {"GIN": _bottle(user), "RUM": _bottle(user, "Havana Club 3", "white rum"), "OK": _bottle(user, "Aperol", "x")}
    _as_user(monkeypatch, session, user)
    bad = json.loads(json.dumps(bad).replace('"GIN"', f'"{ids["GIN"]}"').replace('"RUM"', f'"{ids["RUM"]}"'))
    before = (await get_bar())["bottles"]

    with pytest.raises(McpToolError, match=message):
        await update_bar_bottles(
            add=[{"name": "Fine", "kind": "vodka"}, *bad.get("add", [])],
            update=bad.get("update"),
            remove=[ids["OK"], *bad.get("remove", [])],
        )

    assert (await get_bar())["bottles"] == before


@pytest.mark.asyncio
async def test_save_cocktail_creates(
    monkeypatch: pytest.MonkeyPatch, session: Session, unique_user_fn_scoped: TestUser
):
    user = unique_user_fn_scoped
    _as_user(monkeypatch, session, user)
    _serve_image(monkeypatch, _png())

    result = await save_cocktail(
        name="Gin tonic",
        ingredients=[
            {"name": "gin", "quantity": 5, "unit": "cl"},
            "15 cl de tonic",
            {"name": "lime", "optional": True},
        ],
        instructions="Build over ice.",
        image_url=IMAGE_URL,
    )

    assert result["missing"] == ["gin", "tonic"]
    assert [(i["quantity"], i["unit"], i["name"], i["optional"]) for i in result["ingredients"]] == [
        (5, "cl", "gin", False),
        (15, "cl", "tonic", False),
        (None, None, "lime", True),
    ]
    assert result["has_image"] is True
    assert await get_cocktail(result["id"]) == result


@pytest.mark.asyncio
async def test_save_cocktail_partial_update(
    monkeypatch: pytest.MonkeyPatch, session: Session, unique_user_fn_scoped: TestUser
):
    user = unique_user_fn_scoped
    cocktail_id = _negroni(user, glass="tumbler", instructions="Stir.")
    _as_user(monkeypatch, session, user)
    _serve_image(monkeypatch, _png())
    before = await save_cocktail(id=cocktail_id, image_url=IMAGE_URL)
    assert before["has_image"] is True

    noted = await save_cocktail(id=cocktail_id, note="Christmas")
    assert noted == {**before, "note": "Christmas"}

    cleared = await save_cocktail(id=cocktail_id, glass="", ingredients=["6 cl gin"])
    assert cleared["glass"] is None
    assert [i["name"] for i in cleared["ingredients"]] == ["gin"]
    assert cleared["note"] == "Christmas"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "content, content_type",
    [(None, ""), (b"<html>", "text/html"), (b"broken", "image/png"), (_png()[:60], "image/png")],
)
async def test_save_cocktail_bad_image_saves_nothing(
    monkeypatch: pytest.MonkeyPatch,
    session: Session,
    unique_user_fn_scoped: TestUser,
    content: bytes | None,
    content_type: str,
):
    user = unique_user_fn_scoped
    cocktail_id = _negroni(user)
    _as_user(monkeypatch, session, user)
    _serve_image(monkeypatch, content, content_type)
    before = await get_cocktail(cocktail_id)

    with pytest.raises(McpToolError, match="Nothing was saved"):
        await save_cocktail(name="Spritz", image_url=IMAGE_URL)
    with pytest.raises(McpToolError, match="Nothing was saved"):
        await save_cocktail(id=cocktail_id, name="Spritz", image_url=IMAGE_URL)

    assert await get_cocktail(cocktail_id) == before
    assert len((await get_bar())["cocktails"]) == 1


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "fields, message",
    [
        ({}, "name"),
        ({"name": "x", "ingredients": "gin"}, "list"),
        ({"name": "x", "ingredients": [{"name": "gin", "amount": 3}]}, "unknown key"),
        ({"name": "x", "ingredients": [{"name": "gin", "quantity": -1}]}, "ingredients"),
        ({"name": "x", "ingredients": ["  "]}, "ingredients"),
        ({"name": "x", "source_url": "ftp://x"}, "source_url"),
        ({"name": "x", "image_url": "ftp://x"}, "image_url"),
    ],
)
async def test_save_refuses_bad_fields(
    monkeypatch: pytest.MonkeyPatch,
    session: Session,
    unique_user_fn_scoped: TestUser,
    fields: dict[str, Any],
    message: str,
):
    _as_user(monkeypatch, session, unique_user_fn_scoped)
    with pytest.raises(McpToolError, match=message):
        await save_cocktail(**fields)
    assert (await get_bar())["cocktails"] == []


@pytest.mark.asyncio
async def test_import_reports_existing(
    monkeypatch: pytest.MonkeyPatch, session: Session, unique_user_fn_scoped: TestUser
):
    recipe = {"@context": "https://schema.org", "@type": "Recipe", "name": "Negroni", "recipeIngredient": ["3 cl gin"]}
    page = f'<html><head><script type="application/ld+json">{json.dumps(recipe)}</script></head></html>'

    async def fake_fetch(url: str, *_: Any, **__: Any) -> FetchResult:
        return FetchResult(page.encode(), 200, url, httpx.Headers(), "utf-8")

    monkeypatch.setattr(recipe_scraper, "resilient_fetch", fake_fetch)
    _as_user(monkeypatch, session, unique_user_fn_scoped)

    first = await import_cocktail_from_url("https://example.com/negroni")
    second = await import_cocktail_from_url("https://example.com/negroni/")

    assert first["already_existed"] is False
    assert first["name"] == "Negroni"
    assert second == {**first, "already_existed": True}


@pytest.mark.asyncio
@pytest.mark.parametrize("url", ["http://127.0.0.1/negroni", "not a link", None])
async def test_import_error_is_readable(
    monkeypatch: pytest.MonkeyPatch, session: Session, unique_user_fn_scoped: TestUser, url: Any
):
    _as_user(monkeypatch, session, unique_user_fn_scoped)
    with pytest.raises(McpToolError, match="127.0.0.1|web link"):
        await import_cocktail_from_url(url)


@pytest.mark.asyncio
async def test_delete_cocktail(monkeypatch: pytest.MonkeyPatch, session: Session, unique_user_fn_scoped: TestUser):
    user = unique_user_fn_scoped
    cocktail_id = _negroni(user)
    _as_user(monkeypatch, session, user)
    _serve_image(monkeypatch, _png())
    await save_cocktail(id=cocktail_id, image_url=IMAGE_URL)

    assert await delete_cocktail(cocktail_id) == {"deleted": {"id": cocktail_id, "name": "Negroni"}}

    assert (await get_bar())["cocktails"] == []
    assert not CocktailImageService(cocktail_id).dir_data.exists()  # type: ignore[arg-type]


@pytest.mark.asyncio
async def test_scopes(monkeypatch: pytest.MonkeyPatch, session: Session, unique_user_fn_scoped: TestUser):
    user = unique_user_fn_scoped
    cocktail_id = _negroni(user)
    _as_user(monkeypatch, session, user, scopes=["recipes:read"])

    await get_bar()
    await get_cocktail(cocktail_id)
    with pytest.raises(McpToolError, match="missing required scope: pantry:write"):
        await update_bar_bottles(add=[{"name": "Gin", "kind": "gin"}])
    for call in (
        save_cocktail(name="Spritz"),
        import_cocktail_from_url("https://example.com/negroni"),
        delete_cocktail(cocktail_id),
    ):
        with pytest.raises(McpToolError, match="missing required scope: recipes:write"):
            await call


@pytest.mark.asyncio
async def test_other_household(
    monkeypatch: pytest.MonkeyPatch, session: Session, unique_user_fn_scoped: TestUser, h2_user: TestUser
):
    bottle_id = _bottle(h2_user)
    cocktail_id = _negroni(h2_user)
    _as_user(monkeypatch, session, unique_user_fn_scoped)

    assert await get_bar() == {"bottles": [], "cocktails": []}
    for call in (
        get_cocktail(cocktail_id),
        save_cocktail(id=cocktail_id, name="Mine"),
        delete_cocktail(cocktail_id),
        update_bar_bottles(update=[{"id": bottle_id, "level": "out"}]),
        update_bar_bottles(remove=[bottle_id]),
    ):
        with pytest.raises(McpToolError, match="not found"):
            await call
    assert BarService(h2_user.repos).get_cocktail(cocktail_id).name == "Negroni"  # type: ignore[arg-type]


@pytest.mark.asyncio
async def test_existing_tools_do_not_show_bar(
    monkeypatch: pytest.MonkeyPatch, session: Session, unique_user_fn_scoped: TestUser
):
    user = unique_user_fn_scoped
    _bottle(user)
    _negroni(user)
    _as_user(monkeypatch, session, user)

    results = [
        await search_recipes(),
        await search_foods("gin"),
        await get_pantry(),
        await get_household_context(),
    ]

    shown = json.dumps(results, default=str)
    assert "Negroni" not in shown
    assert "Tanqueray" not in shown
