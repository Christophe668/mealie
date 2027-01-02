"""Reads an ingredient line of a cocktail page: "4 cl de gin" is 4, cl, gin. Pure, French and English.

Mealie's own ingredient parsers look foods and units up in the food data, which the bar stays out of. A line
this can't read is kept whole as the name, so nothing is lost."""

import re
import unicodedata

from mealie.schema.household.bar import BarIngredientIn
from mealie.services.claude_context.text_limits import MAX_NAME, MAX_QUANTITY

from .vocabulary import UNITS

_FRACTIONS = "½⅓⅔¼¾⅕⅖⅗⅘⅙⅚⅛⅜⅝⅞"
# "1 1/2", "1-1/2", "1 ½", "1½", "3/4", "½", "1,5", "2"
_NUMBER = rf"(?:\d+(?:\s+|-)\d+/\d+|\d+(?:\s*|-)[{_FRACTIONS}]|\d+/\d+|[{_FRACTIONS}]|\d+(?:[.,]\d+)?)"
_QUANTITY = re.compile(rf"(?P<low>{_NUMBER})(?:\s*(?:-|–|—|\bà\b|\bto\b|\bou\b|\bor\b)\s*{_NUMBER})?", re.IGNORECASE)
_BULLET = re.compile(r"^[-–—•*·]\s+")
_LINKING_WORD = re.compile(r"^(?:(?:de la|de|du|des|of)\s+|(?:de l|d)['’]\s*)", re.IGNORECASE)

_GARNISH_FIRST = re.compile(
    r"^(?:(?:garnish|garniture|d[ée]coration|d[ée]cor)\s*:\s*"
    r"|garnish with\s+(?:an?\s+|the\s+)?"
    r"|(?:d[ée]corer|garnir)\s+(?:avec\s+|de\s+|d['’]\s*)(?:une?\s+)?)",
    re.IGNORECASE,
)
_GARNISH_LAST = re.compile(
    r"[\s,(–-]*(?:\b(?:(?:for|to|as)(?: an?| the)? )?garnish(?:ing)?|\b(?:to serve|for serving)|\boptional"
    r"|\bpour (?:la |le )?(?:d[ée]cor(?:er|ation)?|garnir|garniture|servir|service)"
    r"|\b(?:facultati(?:f|ve)|optionnel(?:le)?))\)?\.?$",
    re.IGNORECASE,
)
# "mint leaves, plus extra to serve": only the extra is for show, the mint is needed
_PLUS_EXTRA = re.compile(r"[\s,(]+plus\s.*$", re.IGNORECASE)


def _fold(text: str) -> str:
    """Lower case without accents, keeping every character's position."""
    return "".join(unicodedata.normalize("NFD", char)[0].lower()[:1] for char in text)


_UNIT_NAMES = {_fold(spelling): unit for unit, others in UNITS.items() for spelling in (unit, *others)}
_UNIT = re.compile(
    "(" + "|".join(re.escape(name) for name in sorted(_UNIT_NAMES, key=len, reverse=True)) + r")\.?(?=[\s/(),]|$)"
)
# the same amount in another measure: "(2 oz)", "/ 60 ml"
_OTHER_MEASURE = re.compile(rf"^\s*(?:\(\s*{_NUMBER}\s*{_UNIT.pattern}\s*\)|/\s*{_NUMBER}\s*{_UNIT.pattern})")


def _value(text: str) -> float | None:
    total = 0.0
    for part in re.sub(rf"([{_FRACTIONS}])", r" \1", text).replace("-", " ").split():
        if "/" in part:
            top, bottom = part.split("/")
            if int(bottom) == 0:
                return None
            total += int(top) / int(bottom)
        elif part in _FRACTIONS:
            total += unicodedata.numeric(part)
        else:
            total += float(part.replace(",", "."))
    return round(total, 2)


def parse_line(line: str) -> BarIngredientIn:
    """One ingredient line. `line` must hold some text."""
    text = _BULLET.sub("", " ".join(unicodedata.normalize("NFC", line).split()))
    bare = _GARNISH_LAST.sub("", _GARNISH_FIRST.sub("", text)).strip()
    optional = bool(bare) and bare != text
    text = bare or text
    if optional and (needed := _PLUS_EXTRA.sub("", text)) != text:
        text, optional = needed, False

    quantity, unit, name = _split(text)
    return BarIngredientIn(name=name[:MAX_NAME], quantity=quantity, unit=unit, optional=optional)


def _split(text: str) -> tuple[float | None, str | None, str]:
    whole = (None, None, text)
    amount = _QUANTITY.match(text)
    if amount is None:
        return whole
    value = _value(amount["low"])
    if value is None or value > MAX_QUANTITY:
        return whole

    after = text[amount.end() :]
    rest = after.lstrip()
    unit = None
    if measure := _UNIT.match(_fold(rest)):
        unit = _UNIT_NAMES[measure[1]]
        rest = rest[measure.end() :]
        if other := _OTHER_MEASURE.match(_fold(rest)):
            rest = rest[other.end() :]
        rest = _LINKING_WORD.sub("", rest.strip())
    elif after == rest:
        # "7-Up", "7Up": the number is part of the name
        return whole
    name = rest.strip(" ,")
    return (value or None, unit, name) if name else whole
