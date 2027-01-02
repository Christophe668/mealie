import io
from typing import Any
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from mealie.core.config import get_app_dirs
from tests.utils.fixture_schemas import TestUser

BOTTLES = "/api/households/bar/bottles"
COCKTAILS = "/api/households/bar/cocktails"
PANTRY = "/api/households/pantry"


def _png() -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (40, 30), "red").save(buffer, "PNG")
    return buffer.getvalue()


def _post(api_client: TestClient, user: TestUser, url: str, payload: dict[str, Any]) -> dict[str, Any]:
    response = api_client.post(url, json=payload, headers=user.token)
    assert response.status_code == 201, response.text
    return response.json()


def _get(api_client: TestClient, user: TestUser, url: str) -> Any:
    response = api_client.get(url, headers=user.token)
    assert response.status_code == 200, response.text
    return response.json()


def _bottle(api_client: TestClient, user: TestUser, name: str, kind: str, **fields: Any) -> dict[str, Any]:
    return _post(api_client, user, BOTTLES, {"name": name, "kind": kind, **fields})


def _cocktail(api_client: TestClient, user: TestUser, name: str, *ingredients: str, **fields: Any) -> dict[str, Any]:
    return _post(
        api_client, user, COCKTAILS, {"name": name, "ingredients": [{"name": i} for i in ingredients], **fields}
    )


def _upload(api_client: TestClient, user: TestUser, cocktail_id: str, content: bytes, extension: str = "png"):
    return api_client.put(
        f"{COCKTAILS}/{cocktail_id}/image",
        files={"image": ("photo", content)},
        data={"extension": extension},
        headers=user.token,
    )


def _photo(api_client: TestClient, cocktail_id: str, name: str = "original.webp"):
    return api_client.get(f"/api/media/cocktails/{cocktail_id}/images/{name}")


def test_bottle_crud(api_client: TestClient, unique_user_fn_scoped: TestUser):
    user = unique_user_fn_scoped
    created = _bottle(api_client, user, "Martini", "vermouth rouge", openedOn="2026-10-02")
    assert created["level"] == "full"
    url = f"{BOTTLES}/{created['id']}"

    response = api_client.put(
        url, json={"name": "Martini Rosso", "kind": "vermouth rouge", "level": "low"}, headers=user.token
    )
    assert response.status_code == 200
    assert _get(api_client, user, url)["name"] == "Martini Rosso"
    assert _get(api_client, user, url)["level"] == "low"
    # PUT replaces the whole bottle
    assert _get(api_client, user, url)["openedOn"] is None

    assert api_client.delete(url, headers=user.token).status_code == 200
    assert api_client.get(url, headers=user.token).status_code == 404
    assert _get(api_client, user, BOTTLES) == []


def test_two_gins_stay_two_bottles(api_client: TestClient, unique_user_fn_scoped: TestUser):
    user = unique_user_fn_scoped
    _bottle(api_client, user, "Tanqueray", "gin")
    _bottle(api_client, user, "Tanqueray", "gin")
    assert len(_get(api_client, user, BOTTLES)) == 2


@pytest.mark.parametrize("url, payload", [(BOTTLES, {"name": " ", "kind": "gin"}), (COCKTAILS, {"name": ""})])
def test_blank_name_is_422(api_client: TestClient, unique_user: TestUser, url: str, payload: dict[str, Any]):
    assert api_client.post(url, json=payload, headers=unique_user.token).status_code == 422


def test_cocktail_crud(api_client: TestClient, unique_user_fn_scoped: TestUser):
    user = unique_user_fn_scoped
    payload = {
        "name": "Daiquiri",
        "glass": "coupe",
        "instructions": "Shake.\nStrain.",
        "ingredients": [
            {"name": "rhum blanc", "quantity": 6, "unit": "cl"},
            {"name": "lime wheel", "optional": True},
        ],
    }
    created = _post(api_client, user, COCKTAILS, payload)
    assert created["ingredients"][0] == {
        "name": "rhum blanc",
        "quantity": 6,
        "unit": "cl",
        "optional": False,
        "available": False,
    }
    assert _get(api_client, user, COCKTAILS) == [created]

    url = f"{COCKTAILS}/{created['id']}"
    changed = api_client.put(url, json={"name": "Rum sour", "ingredients": [{"name": "rum"}]}, headers=user.token)
    assert changed.status_code == 200
    assert changed.json()["glass"] is None
    assert [i["name"] for i in _get(api_client, user, url)["ingredients"]] == ["rum"]

    assert api_client.delete(url, headers=user.token).status_code == 200
    assert api_client.get(url, headers=user.token).status_code == 404


def test_cocktail_status(api_client: TestClient, unique_user_fn_scoped: TestUser):
    user = unique_user_fn_scoped
    gin = _bottle(api_client, user, "Tanqueray", "gin")
    _bottle(api_client, user, "Campari", "bitter")
    negroni = _cocktail(api_client, user, "Negroni", "gin", "Campari", "vermouth rouge")
    assert (negroni["status"], negroni["missing"]) == ("almost", ["vermouth rouge"])

    _bottle(api_client, user, "Martini", "vermouth rouge")
    negroni = _get(api_client, user, f"{COCKTAILS}/{negroni['id']}")
    assert (negroni["status"], negroni["missing"]) == ("ready", [])

    api_client.put(
        f"{BOTTLES}/{gin['id']}", json={"name": "Tanqueray", "kind": "gin", "level": "out"}, headers=user.token
    )
    (negroni,) = _get(api_client, user, COCKTAILS)
    assert (negroni["status"], negroni["missing"]) == ("almost", ["gin"])


def test_pantry_lime_counts_and_is_untouched(api_client: TestClient, unique_user_fn_scoped: TestUser):
    user = unique_user_fn_scoped
    _post(api_client, user, PANTRY, {"name": "citron vert"})
    before = _get(api_client, user, PANTRY)

    cocktail = _cocktail(api_client, user, "Lime", "lime juice")

    assert cocktail["status"] == "ready"
    assert _get(api_client, user, PANTRY) == before


def test_other_household_gets_404(api_client: TestClient, unique_user: TestUser, h2_user: TestUser):
    bottle = _bottle(api_client, unique_user, "Tanqueray", "gin")
    cocktail = _cocktail(api_client, unique_user, "Negroni", "gin")
    mine = {f"{BOTTLES}/{bottle['id']}": bottle, f"{COCKTAILS}/{cocktail['id']}": cocktail}

    for url in mine:
        assert api_client.get(url, headers=h2_user.token).status_code == 404
        payload = {"name": "Stolen", "kind": "gin"}
        assert api_client.put(url, json=payload, headers=h2_user.token).status_code == 404
        assert api_client.delete(url, headers=h2_user.token).status_code == 404
    assert _upload(api_client, h2_user, cocktail["id"], _png()).status_code == 404
    assert api_client.delete(f"{COCKTAILS}/{cocktail['id']}/image", headers=h2_user.token).status_code == 404
    assert cocktail["id"] not in {c["id"] for c in _get(api_client, h2_user, COCKTAILS)}

    for url, saved in mine.items():
        assert _get(api_client, unique_user, url)["name"] == saved["name"]
    assert _photo(api_client, cocktail["id"]).status_code == 404


def test_login_is_needed(api_client: TestClient):
    for url in (BOTTLES, COCKTAILS):
        assert api_client.get(url).status_code == 401


def test_photo_upload_serve_delete(api_client: TestClient, unique_user: TestUser):
    cocktail = _cocktail(api_client, unique_user, "Negroni")
    assert cocktail["image"] is None

    response = _upload(api_client, unique_user, cocktail["id"], _png())
    assert response.status_code == 200
    assert response.json()["image"]
    for name in ("original.webp", "min-original.webp", "tiny-original.webp"):
        photo = _photo(api_client, cocktail["id"], name)
        assert photo.status_code == 200
        assert photo.headers["content-type"] == "image/webp"

    response = api_client.delete(f"{COCKTAILS}/{cocktail['id']}/image", headers=unique_user.token)
    assert response.status_code == 200
    assert response.json()["image"] is None
    assert _photo(api_client, cocktail["id"]).status_code == 404


def test_update_keeps_photo(api_client: TestClient, unique_user: TestUser):
    cocktail = _cocktail(api_client, unique_user, "Negroni")
    image = _upload(api_client, unique_user, cocktail["id"], _png()).json()["image"]

    response = api_client.put(f"{COCKTAILS}/{cocktail['id']}", json={"name": "Sbagliato"}, headers=unique_user.token)

    assert response.json()["image"] == image
    assert _photo(api_client, cocktail["id"]).status_code == 200


def test_bad_photo(api_client: TestClient, unique_user: TestUser):
    cocktail = _cocktail(api_client, unique_user, "Negroni")
    image = _upload(api_client, unique_user, cocktail["id"], _png()).json()["image"]

    assert _upload(api_client, unique_user, cocktail["id"], _png(), "txt").status_code == 400
    assert _upload(api_client, unique_user, cocktail["id"], b"not an image").status_code == 400
    assert _upload(api_client, unique_user, cocktail["id"], _png()[:60]).status_code == 400

    assert _get(api_client, unique_user, f"{COCKTAILS}/{cocktail['id']}")["image"] == image
    assert _photo(api_client, cocktail["id"]).status_code == 200


def test_deleting_cocktail_removes_folder(api_client: TestClient, unique_user: TestUser):
    cocktail = _cocktail(api_client, unique_user, "Negroni")
    _upload(api_client, unique_user, cocktail["id"], _png())
    folder = get_app_dirs().COCKTAIL_DATA_DIR / cocktail["id"]
    assert folder.exists()

    api_client.delete(f"{COCKTAILS}/{cocktail['id']}", headers=unique_user.token)

    assert not folder.exists()


def _upload_bottle(api_client: TestClient, user: TestUser, bottle_id: str, content: bytes, extension: str = "png"):
    return api_client.put(
        f"{BOTTLES}/{bottle_id}/image",
        files={"image": ("photo", content)},
        data={"extension": extension},
        headers=user.token,
    )


def _bottle_photo(api_client: TestClient, bottle_id: str, name: str = "original.webp"):
    return api_client.get(f"/api/media/bottles/{bottle_id}/images/{name}")


def test_bottle_photo_upload_serve_delete(api_client: TestClient, unique_user: TestUser):
    bottle = _bottle(api_client, unique_user, "Tanqueray", "gin")
    assert bottle["image"] is None

    response = _upload_bottle(api_client, unique_user, bottle["id"], _png())
    assert response.status_code == 200
    assert response.json()["image"]
    for name in ("original.webp", "min-original.webp", "tiny-original.webp"):
        photo = _bottle_photo(api_client, bottle["id"], name)
        assert photo.status_code == 200
        assert photo.headers["content-type"] == "image/webp"

    response = api_client.delete(f"{BOTTLES}/{bottle['id']}/image", headers=unique_user.token)
    assert response.status_code == 200
    assert response.json()["image"] is None
    assert _bottle_photo(api_client, bottle["id"]).status_code == 404


def test_bottle_update_and_bad_photo_keep_the_photo(api_client: TestClient, unique_user: TestUser):
    bottle = _bottle(api_client, unique_user, "Tanqueray", "gin")
    url = f"{BOTTLES}/{bottle['id']}"
    image = _upload_bottle(api_client, unique_user, bottle["id"], _png()).json()["image"]

    response = api_client.put(url, json={"name": "Tanqueray Ten", "kind": "gin"}, headers=unique_user.token)
    assert response.json()["image"] == image
    assert _upload_bottle(api_client, unique_user, bottle["id"], _png(), "txt").status_code == 400
    assert _upload_bottle(api_client, unique_user, bottle["id"], b"not an image").status_code == 400

    assert _get(api_client, unique_user, url)["image"] == image
    assert _bottle_photo(api_client, bottle["id"]).status_code == 200


def test_deleting_bottle_removes_folder(api_client: TestClient, unique_user: TestUser):
    bottle = _bottle(api_client, unique_user, "Tanqueray", "gin")
    _upload_bottle(api_client, unique_user, bottle["id"], _png())
    folder = get_app_dirs().BOTTLE_DATA_DIR / bottle["id"]
    assert folder.exists()

    api_client.delete(f"{BOTTLES}/{bottle['id']}", headers=unique_user.token)

    assert not folder.exists()


def test_bottle_photo_of_another_household(api_client: TestClient, unique_user: TestUser, h2_user: TestUser):
    bottle = _bottle(api_client, h2_user, "Tanqueray", "gin")
    _upload_bottle(api_client, h2_user, bottle["id"], _png())

    assert _upload_bottle(api_client, unique_user, bottle["id"], _png()).status_code == 404
    response = api_client.delete(f"{BOTTLES}/{bottle['id']}/image", headers=unique_user.token)
    assert response.status_code == 404
    assert _bottle_photo(api_client, bottle["id"]).status_code == 200


def test_looking_for_a_missing_photo_creates_nothing(api_client: TestClient):
    unknown = str(uuid4())
    assert _photo(api_client, unknown).status_code == 404
    assert not (get_app_dirs().COCKTAIL_DATA_DIR / unknown).exists()


def food_data(user: TestUser) -> dict[str, Any]:
    """Everything Bar must leave alone: the group's recipe data, the pantry and the recipe folders."""
    repos = user.repos
    repos.session.expire_all()
    tables = {
        "recipes": repos.recipes,
        "foods": repos.ingredient_foods,
        "units": repos.ingredient_units,
        "tags": repos.tags,
        "categories": repos.categories,
        "pantry": repos.pantry_items,
    }
    ids = {name: {str(row.id) for row in repo.get_all(limit=-1)} for name, repo in tables.items()}
    return {**ids, "folders": {path.name for path in get_app_dirs().RECIPE_DATA_DIR.iterdir()}}


def test_bar_leaves_food_data_alone(api_client: TestClient, unique_user: TestUser):
    before = food_data(unique_user)

    bottle = _bottle(api_client, unique_user, "Tanqueray", "gin")
    cocktail = _cocktail(api_client, unique_user, "Negroni", "gin", "Campari")
    _upload(api_client, unique_user, cocktail["id"], _png())
    api_client.put(f"{COCKTAILS}/{cocktail['id']}", json={"name": "Neat"}, headers=unique_user.token)
    assert food_data(unique_user) == before
    api_client.delete(f"{COCKTAILS}/{cocktail['id']}", headers=unique_user.token)
    api_client.delete(f"{BOTTLES}/{bottle['id']}", headers=unique_user.token)

    assert food_data(unique_user) == before
