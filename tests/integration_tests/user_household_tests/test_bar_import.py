import json
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from mealie.pkgs import safehttp
from mealie.pkgs.safehttp import FetchResult
from mealie.services.scraper import recipe_scraper
from tests.integration_tests.user_household_tests.test_bar_routes import COCKTAILS, _get, _photo, _png, food_data
from tests.utils.factories import random_string
from tests.utils.fixture_schemas import TestUser

IMPORT = f"{COCKTAILS}/import"


def _page(**recipe: Any) -> str:
    data = {
        "@context": "https://schema.org",
        "@type": "Recipe",
        "name": "Negroni",
        "recipeIngredient": ["3 cl de gin", "3 cl de Campari", "Orange twist, for garnish"],
        "recipeInstructions": [{"@type": "HowToStep", "text": "Stir."}, {"@type": "HowToStep", "text": "Serve."}],
        **recipe,
    }
    return f'<html><head><script type="application/ld+json">{json.dumps(data)}</script></head><body></body></html>'


def _serve(monkeypatch: pytest.MonkeyPatch, page: str | None, photo: bytes | None = None) -> None:
    """The web for these tests: every page is `page` and every picture is `photo`; None means no answer."""

    async def fetch_page(url: str, *_: Any, **__: Any) -> FetchResult | None:
        return None if page is None else _result(url, page.encode(), "text/html")

    async def fetch_photo(url: str, *_: Any, **__: Any) -> FetchResult | None:
        return None if photo is None else _result(url, photo, "image/png")

    monkeypatch.setattr(recipe_scraper, "resilient_fetch", fetch_page)
    monkeypatch.setattr(safehttp, "resilient_fetch", fetch_photo)


def _result(url: str, content: bytes, content_type: str) -> FetchResult:
    headers = httpx.Headers({"content-type": content_type})
    return FetchResult(content=content, status_code=200, url=url, headers=headers, encoding="utf-8")


def _url() -> str:
    return f"https://example.com/{random_string()}"


def _import(api_client: TestClient, user: TestUser, url: str):
    return api_client.post(IMPORT, json={"url": url}, headers=user.token)


def test_import_saves_cocktail(api_client: TestClient, unique_user: TestUser, monkeypatch: pytest.MonkeyPatch):
    _serve(monkeypatch, _page(image="https://example.com/negroni.png"), _png())
    url = _url()

    response = _import(api_client, unique_user, url)

    assert response.status_code == 201, response.text
    cocktail = response.json()
    assert cocktail["name"] == "Negroni"
    assert cocktail["instructions"] == "Stir.\nServe."
    assert cocktail["sourceUrl"] == url
    assert [(i["quantity"], i["unit"], i["name"], i["optional"]) for i in cocktail["ingredients"]] == [
        (3, "cl", "gin", False),
        (3, "cl", "Campari", False),
        (None, None, "Orange twist", True),
    ]
    assert cocktail["image"]
    assert _photo(api_client, cocktail["id"]).status_code == 200


@pytest.mark.parametrize(
    "recipe_yield, quantity",
    [
        ("4 servings", 5),
        ("4 personnes", 5),
        ("2 cocktails", 10),
        ("1 serving", 20),
        (None, 20),
        ("3 servings", 6.67),
    ],
)
def test_import_divides_by_servings(
    api_client: TestClient,
    unique_user: TestUser,
    monkeypatch: pytest.MonkeyPatch,
    recipe_yield: str | None,
    quantity: float,
):
    fields = {"recipeYield": recipe_yield} if recipe_yield else {}
    _serve(monkeypatch, _page(recipeIngredient=["20 cl gin", "Ice"], **fields))

    cocktail = _import(api_client, unique_user, _url()).json()

    assert [i["quantity"] for i in cocktail["ingredients"]] == [quantity, None]


def _assert_refused(api_client: TestClient, user: TestUser, url: str) -> None:
    before = _get(api_client, user, COCKTAILS)
    response = _import(api_client, user, url)
    assert response.status_code == 400
    assert response.json()["detail"]["message"]
    assert _get(api_client, user, COCKTAILS) == before


def test_import_page_without_recipe(api_client: TestClient, unique_user: TestUser, monkeypatch: pytest.MonkeyPatch):
    page = '<html><head><meta property="og:title" content="Negroni"></head><body>A nice drink.</body></html>'
    _serve(monkeypatch, page)
    _assert_refused(api_client, unique_user, _url())


def test_import_recipe_without_ingredients(
    api_client: TestClient, unique_user: TestUser, monkeypatch: pytest.MonkeyPatch
):
    _serve(monkeypatch, _page(recipeIngredient=[]))
    _assert_refused(api_client, unique_user, _url())


def test_import_unreachable(api_client: TestClient, unique_user: TestUser, monkeypatch: pytest.MonkeyPatch):
    _serve(monkeypatch, None)
    _assert_refused(api_client, unique_user, _url())


def test_import_refuses_private_address(api_client: TestClient, unique_user: TestUser):
    _assert_refused(api_client, unique_user, "http://127.0.0.1/")


@pytest.mark.parametrize("photo", [None, b"not an image"])
def test_import_photo_failure_keeps_cocktail(
    api_client: TestClient, unique_user: TestUser, monkeypatch: pytest.MonkeyPatch, photo: bytes | None
):
    _serve(monkeypatch, _page(image="https://example.com/negroni.png"), photo)

    response = _import(api_client, unique_user, _url())

    assert response.status_code == 201
    assert response.json()["image"] is None


def test_import_same_link_twice_returns_existing(
    api_client: TestClient, unique_user_fn_scoped: TestUser, monkeypatch: pytest.MonkeyPatch
):
    user = unique_user_fn_scoped
    _serve(monkeypatch, _page())
    url = _url()
    first = _import(api_client, user, url)

    second = _import(api_client, user, f"{url}#steps")

    assert (first.status_code, second.status_code) == (201, 200)
    assert second.json()["id"] == first.json()["id"]
    assert len(_get(api_client, user, COCKTAILS)) == 1


def test_import_cleans_control_characters(
    api_client: TestClient, unique_user: TestUser, monkeypatch: pytest.MonkeyPatch
):
    _serve(monkeypatch, _page(recipeIngredient=["3 cl g\x00in"], recipeInstructions="Sti\x00r."))

    cocktail = _import(api_client, unique_user, _url()).json()

    assert cocktail["ingredients"][0]["name"] == "gin"
    assert cocktail["instructions"] == "Stir."


def test_import_shortens_a_very_long_page(
    api_client: TestClient, unique_user: TestUser, monkeypatch: pytest.MonkeyPatch
):
    _serve(
        monkeypatch,
        _page(name="N" * 500, recipeIngredient=[f"{n} cl gin" for n in range(1, 151)], recipeInstructions="a" * 9000),
    )
    response = _import(api_client, unique_user, _url())
    assert response.status_code == 201
    assert len(response.json()["ingredients"]) == 100


def test_import_leaves_food_data_alone(api_client: TestClient, unique_user: TestUser, monkeypatch: pytest.MonkeyPatch):
    _serve(monkeypatch, _page(image="https://example.com/negroni.png", keywords="bitter"), _png())
    before = food_data(unique_user)

    assert _import(api_client, unique_user, _url()).status_code == 201

    assert food_data(unique_user) == before
