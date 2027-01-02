from typing import TYPE_CHECKING

import sqlalchemy as sa
import sqlalchemy.orm as orm
from pydantic import ConfigDict
from sqlalchemy.orm import Mapped, mapped_column

from .._model_base import BaseMixins, FilterableColumn, SqlAlchemyBase
from .._model_utils.auto_init import auto_init
from .._model_utils.guid import GUID
from ..recipe.ingredient import households_to_ingredient_foods
from ..recipe.tool import households_to_tools
from .household_to_recipe import HouseholdToRecipe

if TYPE_CHECKING:
    from ..group import Group
    from ..recipe import IngredientFoodModel, RecipeModel, Tool
    from ..users import User
    from . import (
        BarBottle,
        BarCocktail,
        CookBook,
        GroupEventNotifierModel,
        GroupInviteToken,
        GroupRecipeAction,
        GroupWebhooksModel,
        HouseholdMealPreferences,
        HouseholdMemberProfile,
        HouseholdPreferencesModel,
        PantryItem,
        RecipeFeedback,
    )


class Household(SqlAlchemyBase, BaseMixins):
    __tablename__ = "households"
    __table_args__ = (
        sa.UniqueConstraint("group_id", "name", name="household_name_group_id_key"),
        sa.UniqueConstraint("group_id", "slug", name="household_slug_group_id_key"),
    )

    id: FilterableColumn[GUID] = mapped_column(GUID, primary_key=True, default=GUID.generate)
    name: FilterableColumn[str] = mapped_column(sa.String, index=True, nullable=False)
    slug: FilterableColumn[str | None] = mapped_column(sa.String, index=True)

    invite_tokens: Mapped[list[GroupInviteToken]] = orm.relationship(
        "GroupInviteToken", back_populates="household", cascade="all, delete-orphan"
    )
    preferences: Mapped[HouseholdPreferencesModel] = orm.relationship(
        "HouseholdPreferencesModel",
        back_populates="household",
        uselist=False,
        single_parent=True,
        cascade="all, delete-orphan",
    )

    group_id: FilterableColumn[GUID] = mapped_column(GUID, sa.ForeignKey("groups.id"), nullable=False, index=True)
    group: Mapped[Group] = orm.relationship("Group", back_populates="households")
    users: Mapped[list[User]] = orm.relationship("User", back_populates="household")

    COMMON_ARGS = {
        "back_populates": "household",
        "cascade": "all, delete-orphan",
        "single_parent": True,
    }

    recipe_actions: Mapped[list[GroupRecipeAction]] = orm.relationship("GroupRecipeAction", **COMMON_ARGS)
    cookbooks: Mapped[list[CookBook]] = orm.relationship("CookBook", **COMMON_ARGS)

    webhooks: Mapped[list[GroupWebhooksModel]] = orm.relationship("GroupWebhooksModel", **COMMON_ARGS)
    group_event_notifiers: Mapped[list[GroupEventNotifierModel]] = orm.relationship(
        "GroupEventNotifierModel", **COMMON_ARGS
    )

    # Households, members and recipes are listed group-wide, and the query filter builder walks any relationship
    # it is not told to skip: without `filterable: False`, `pantry_items.name = "..."` on `/api/groups/households`
    # (or `user.household.recipe_feedback.*` on recipes) would be an oracle on another household's data. The same
    # holds for `member_profiles` and `meal_preferences` (`household.member_profiles.name` on members).
    pantry_items: Mapped[list[PantryItem]] = orm.relationship("PantryItem", **COMMON_ARGS, info={"filterable": False})
    bar_bottles: Mapped[list[BarBottle]] = orm.relationship("BarBottle", **COMMON_ARGS, info={"filterable": False})
    bar_cocktails: Mapped[list[BarCocktail]] = orm.relationship(
        "BarCocktail", **COMMON_ARGS, info={"filterable": False}
    )
    recipe_feedback: Mapped[list[RecipeFeedback]] = orm.relationship(
        "RecipeFeedback", **COMMON_ARGS, info={"filterable": False}
    )
    member_profiles: Mapped[list[HouseholdMemberProfile]] = orm.relationship(
        "HouseholdMemberProfile", **COMMON_ARGS, info={"filterable": False}
    )
    meal_preferences: Mapped[HouseholdMealPreferences | None] = orm.relationship(
        "HouseholdMealPreferences", **COMMON_ARGS, uselist=False, info={"filterable": False}
    )

    made_recipes: Mapped[list[RecipeModel]] = orm.relationship(
        "RecipeModel", secondary=HouseholdToRecipe.__tablename__, back_populates="made_by"
    )
    ingredient_foods_on_hand: Mapped[list[IngredientFoodModel]] = orm.relationship(
        "IngredientFoodModel",
        secondary=households_to_ingredient_foods,
        back_populates="households_with_ingredient_food",
    )
    tools_on_hand: Mapped[list[Tool]] = orm.relationship(
        "Tool", secondary=households_to_tools, back_populates="households_with_tool"
    )

    model_config = ConfigDict(
        exclude={
            "users",
            "webhooks",
            "recipe_actions",
            "cookbooks",
            "preferences",
            "invite_tokens",
            "group_event_notifiers",
            "group",
            "made_recipes",
            "pantry_items",
            "recipe_feedback",
            "member_profiles",
            "meal_preferences",
        }
    )

    @auto_init()
    def __init__(self, **_) -> None:
        pass
