from urllib.parse import urlsplit

import httpx

from mealie.core.root_logger import get_logger
from mealie.lang.providers import Translator
from mealie.pkgs import safehttp
from mealie.repos.repository_factory import AllRepositories
from mealie.schema.household.bar import BarCocktailCreate, BarCocktailOut, BarIngredientIn
from mealie.schema.recipe.recipe import Recipe
from mealie.services.claude_context.recipe_writer import clean_scraped_text, servings_from_yield
from mealie.services.claude_context.text_limits import MAX_INGREDIENTS, MAX_RECIPE_NAME, MAX_TEXT
from mealie.services.scraper.cleaner import NO_IMAGE
from mealie.services.scraper.recipe_scraper import DEFAULT_SCRAPER_STRATEGIES, RecipeScraper
from mealie.services.scraper.scraper_strategies import RecipeScraperOpenGraph

from .bar_service import BarService
from .image_service import CocktailImageService
from .line_parser import parse_line

logger = get_logger()

# Without the OpenGraph one: it makes an empty recipe out of any page with a title
_STRATEGIES = [strategy for strategy in DEFAULT_SCRAPER_STRATEGIES if strategy is not RecipeScraperOpenGraph]

# A yield that counts drinks ("2 cocktails"), on top of the people `servings_from_yield` knows
_DRINKS = frozenset({"cocktail", "cocktails", "drink", "drinks", "verre", "verres", "glass", "glasses"})


class CocktailImportError(ValueError):
    """The page can't be imported. The message is for the person who gave the link; nothing was saved."""


async def import_cocktail(repos: AllRepositories, translator: Translator, url: str) -> tuple[BarCocktailOut, bool]:
    """Saves the cocktail on a web page, for one drink. The flag is False when this page was already
    imported: the saved cocktail comes back as it is."""
    service = BarService(repos)
    if existing := service.find_imported(url):
        return existing, False

    recipe = await _scrape(repos, translator, url)
    cocktail = service.create_cocktail(_to_cocktail(recipe, url))
    if await _save_photo(cocktail, recipe):
        cocktail = service.mark_image(cocktail.id)
    return cocktail, True


async def _scrape(repos: AllRepositories, translator: Translator, url: str) -> Recipe:
    host = urlsplit(url).hostname or url
    try:
        recipe, _ = await RecipeScraper(repos, translator, scrapers=_STRATEGIES).scrape(url)
    except safehttp.InvalidDomainError as e:
        raise CocktailImportError(
            f"Couldn't open {host}: the site doesn't exist, or its address is private or blocked."
        ) from e
    except safehttp.ResponseTooLargeError as e:
        raise CocktailImportError(f"The page at {host} is too large to import.") from e
    except (httpx.RequestError, safehttp.ForceTimeoutException, TimeoutError) as e:
        raise CocktailImportError(f"Couldn't reach {host}. Check the link, or try again later.") from e

    if recipe is None or not _lines(recipe):
        raise CocktailImportError(f"No cocktail found on that page, or {host} refused to show it.")
    return recipe


def _lines(recipe: Recipe) -> list[str]:
    lines = ((line.original_text or line.note or "").strip() for line in recipe.recipe_ingredient)
    return [line for line in lines if line]


def _to_cocktail(recipe: Recipe, url: str) -> BarCocktailCreate:
    clean_scraped_text(recipe)
    steps = [" ".join(step.text.split()) for step in recipe.recipe_instructions or []]
    ingredients = [parse_line(line) for line in _lines(recipe)[:MAX_INGREDIENTS]]
    return BarCocktailCreate(
        name=(recipe.name or "").strip()[:MAX_RECIPE_NAME],
        instructions="\n".join(step for step in steps if step)[:MAX_TEXT],
        source_url=url,
        ingredients=[_for_one(ingredient, _servings(recipe)) for ingredient in ingredients],
    )


def _servings(recipe: Recipe) -> float:
    servings_from_yield(recipe)
    if not recipe.recipe_servings and (recipe.recipe_yield or "").strip().casefold() in _DRINKS:
        return recipe.recipe_yield_quantity or 1
    return recipe.recipe_servings or 1


def _for_one(ingredient: BarIngredientIn, servings: float) -> BarIngredientIn:
    if ingredient.quantity is None or servings <= 1:
        return ingredient
    # never down to 0, which isn't a quantity
    return ingredient.model_copy(update={"quantity": max(round(ingredient.quantity / servings, 2), 0.01)})


async def _save_photo(cocktail: BarCocktailOut, recipe: Recipe) -> bool:
    """Downloads the page's photo. A failure is only logged: the cocktail is saved and worth keeping."""
    if not recipe.image or recipe.image == NO_IMAGE:
        return False
    try:
        return await CocktailImageService(cocktail.id).scrape_image(recipe.image) is not None  # type: ignore[arg-type]
    except Exception:
        logger.exception(f"Could not save the photo of cocktail {cocktail.id}")
        return False
