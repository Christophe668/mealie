import contextlib

import pytest
from mcp.server.auth.provider import AccessToken
from sqlalchemy.orm import Session

from mealie.mcp import auth, context
from mealie.mcp.errors import McpToolError
from mealie.mcp.tools.foods import create_food, search_foods
from mealie.schema.household.pantry import PantryItemCreate
from mealie.schema.labels.multi_purpose_label import MultiPurposeLabelSave
from mealie.schema.recipe.recipe_ingredient import CreateIngredientFoodAlias, SaveIngredientFood
from mealie.services.claude_context.pantry_service import PantryService
from tests.utils.fixture_schemas import TestUser

SCOPES = ["recipes:read", "recipes:write"]


def _as_user(
    monkeypatch: pytest.MonkeyPatch, session: Session, user: TestUser, scopes: list[str] | None = None
) -> None:
    token = AccessToken(token="t", client_id="c", scopes=scopes or SCOPES, subject=str(user.user_id))
    monkeypatch.setattr(context, "get_access_token", lambda: token)
    monkeypatch.setattr(auth, "get_access_token", lambda: token)
    monkeypatch.setattr(context, "session_factory", lambda: contextlib.nullcontext(session))


def _food(user: TestUser, name: str, **extra):
    return user.repos.ingredient_foods.create(SaveIngredientFood(name=name, group_id=user.group_id, **extra))


@pytest.fixture
def user(unique_user_fn_scoped: TestUser) -> TestUser:
    return unique_user_fn_scoped


# ---------------------------------------------------------------------- search_foods


@pytest.mark.asyncio
async def test_search_ranks_exact_word_prefix(monkeypatch: pytest.MonkeyPatch, session: Session, user: TestUser):
    _food(user, "Champignon")
    _food(user, "Champignon de Paris séché")
    _food(user, "Parmesan")
    _as_user(monkeypatch, session, user)

    result = await search_foods("champignon de paris")

    assert [(f["name"], f["match"]) for f in result["items"]] == [
        ("Champignon", "word"),
        ("Champignon de Paris séché", "prefix"),
    ]

    result = await search_foods("champignons")
    assert [(f["name"], f["match"]) for f in result["items"]][0] == ("Champignon", "exact")

    result = await search_foods("PARM")
    assert [(f["name"], f["match"]) for f in result["items"]] == [("Parmesan", "prefix")]


@pytest.mark.asyncio
async def test_search_matches_alias_and_accents(monkeypatch: pytest.MonkeyPatch, session: Session, user: TestUser):
    _food(user, "Crème fraîche", aliases=[CreateIngredientFoodAlias(name="crème épaisse")])
    _as_user(monkeypatch, session, user)

    result = await search_foods("creme epaisse")

    assert [(f["name"], f["match"], f["aliases"]) for f in result["items"]] == [
        ("Crème fraîche", "exact", ["crème épaisse"])
    ]


@pytest.mark.asyncio
async def test_search_tells_what_is_in_the_pantry(monkeypatch: pytest.MonkeyPatch, session: Session, user: TestUser):
    oignon = _food(user, "Oignon")
    _food(user, "Oignon rouge")
    PantryService(user.repos).add_item(PantryItemCreate(name="Oignons jaunes", food_id=oignon.id))
    _as_user(monkeypatch, session, user)

    result = await search_foods("oignon")

    assert [(f["name"], f["in_pantry"]) for f in result["items"]] == [
        ("Oignon", ["Oignons jaunes"]),
        ("Oignon rouge", []),
    ]
    assert result["total"] == 2


@pytest.mark.asyncio
async def test_search_without_query_lists_by_name(monkeypatch: pytest.MonkeyPatch, session: Session, user: TestUser):
    for name in ("Sel", "Ail", "Beurre"):
        _food(user, name)
    _as_user(monkeypatch, session, user)

    result = await search_foods(limit=2)

    assert [f["name"] for f in result["items"]] == ["Ail", "Beurre"] and result["total"] == 3
    assert "match" not in result["items"][0]


@pytest.mark.asyncio
async def test_search_rejects_bad_limit(monkeypatch: pytest.MonkeyPatch, session: Session, user: TestUser):
    _as_user(monkeypatch, session, user)

    with pytest.raises(McpToolError, match="limit"):
        await search_foods("x", limit=0)


# ---------------------------------------------------------------------- create_food


@pytest.mark.asyncio
async def test_create_food_with_everything(monkeypatch: pytest.MonkeyPatch, session: Session, user: TestUser):
    user.repos.group_multi_purpose_labels.create(MultiPurposeLabelSave(name="Légumes", group_id=user.group_id))
    _as_user(monkeypatch, session, user)

    result = await create_food(
        " Champignon ",
        plural_name="Champignons",
        aliases=["champignon de Paris", "Champignon"],
        label="légumes",
        shelf_life_days_opened=4,
        shelf_life_days_unopened=6,
    )

    food = result["food"]
    assert result["already_existed"] is False
    assert (food["name"], food["plural_name"], food["aliases"], food["label"]) == (
        "Champignon",
        "Champignons",
        ["champignon de Paris"],
        "Légumes",
    )
    assert (food["shelf_life_days_opened"], food["shelf_life_days_unopened"]) == (4, 6)
    stored = user.repos.ingredient_foods.get_one(food["id"])
    assert stored is not None  # the repository is scoped to the user's group

    # and recipes now link "champignon de paris" to it
    found = await search_foods("champignon de paris")
    assert [(f["id"], f["match"]) for f in found["items"]] == [(food["id"], "exact")]


@pytest.mark.asyncio
async def test_create_food_returns_existing(monkeypatch: pytest.MonkeyPatch, session: Session, user: TestUser):
    existing = _food(user, "Tomate")
    _as_user(monkeypatch, session, user)

    result = await create_food("tomates")

    assert result["already_existed"] is True and result["food"]["id"] == str(existing.id)
    assert (await search_foods("tomate"))["total"] == 1


@pytest.mark.asyncio
async def test_create_food_refuses_alias_of_another_food(
    monkeypatch: pytest.MonkeyPatch, session: Session, user: TestUser
):
    _food(user, "Parmesan")
    _as_user(monkeypatch, session, user)

    with pytest.raises(McpToolError, match="'parmesan' is already 'Parmesan'"):
        await create_food("Parmigiano", aliases=["Parmesan"])

    assert (await search_foods("parmigiano"))["total"] == 0


@pytest.mark.asyncio
async def test_create_food_unknown_label(monkeypatch: pytest.MonkeyPatch, session: Session, user: TestUser):
    _as_user(monkeypatch, session, user)

    with pytest.raises(McpToolError, match="unknown label 'Rayon X'"):
        await create_food("Orzo", label="Rayon X")

    assert (await search_foods("orzo"))["total"] == 0


@pytest.mark.asyncio
async def test_create_food_validates(monkeypatch: pytest.MonkeyPatch, session: Session, user: TestUser):
    _as_user(monkeypatch, session, user)

    with pytest.raises(McpToolError, match="name"):
        await create_food("!!!")
    with pytest.raises(McpToolError, match="shelf_life_days_opened"):
        await create_food("Orzo", shelf_life_days_opened=-1)


@pytest.mark.asyncio
async def test_create_food_needs_write_scope(monkeypatch: pytest.MonkeyPatch, session: Session, user: TestUser):
    _as_user(monkeypatch, session, user, scopes=["recipes:read"])

    with pytest.raises(McpToolError, match="recipes:write"):
        await create_food("Orzo")


@pytest.mark.asyncio
async def test_food_tool_schemas():
    from mealie.mcp.server import mcp_server

    tools = {tool.name: tool for tool in await mcp_server.list_tools()}
    assert set(tools["search_foods"].input_schema["properties"]) == {"query", "limit"}
    create = tools["create_food"].input_schema
    assert set(create["properties"]) == {
        "name",
        "plural_name",
        "aliases",
        "label",
        "description",
        "shelf_life_days_opened",
        "shelf_life_days_unopened",
    }
    assert create["required"] == ["name"]
