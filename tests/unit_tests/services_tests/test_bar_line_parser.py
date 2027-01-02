import pytest

from mealie.services.bar.line_parser import parse_line


@pytest.mark.parametrize(
    "line, quantity, unit, name, optional",
    [
        ("4 cl de gin", 4, "cl", "gin", False),
        ("1,5 cl de gin", 1.5, "cl", "gin", False),
        ("3 cl de jus de citron vert", 3, "cl", "jus de citron vert", False),
        ("2 traits d'Angostura bitters", 2, "trait", "Angostura bitters", False),
        ("2 traits d’Angostura", 2, "trait", "Angostura", False),
        ("1 ½ oz London dry gin", 1.5, "oz", "London dry gin", False),
        ("1½ oz gin", 1.5, "oz", "gin", False),
        ("½ oz gin", 0.5, "oz", "gin", False),
        ("1 1/2 oz gin", 1.5, "oz", "gin", False),
        ("3/4 oz fresh lime juice", 0.75, "oz", "fresh lime juice", False),
        ("45ml gin", 45, "ml", "gin", False),
        ("2 oz. gin", 2, "oz", "gin", False),
        ("60 ml (2 oz) gin", 60, "ml", "gin", False),
        ("2 oz / 60 ml gin", 2, "oz", "gin", False),
        ("2-3 dashes of orange bitters", 2, "dash", "orange bitters", False),
        ("2 à 3 traits de bitter", 2, "trait", "bitter", False),
        ("2 oz bourbon or rye whiskey", 2, "oz", "bourbon or rye whiskey", False),
        ("1 cuillère à café de sucre", 1, "c. à café", "sucre", False),
        ("8 feuilles de menthe", 8, "feuille", "menthe", False),
        ("1 citron vert", 1, None, "citron vert", False),
        ("2 clementines", 2, None, "clementines", False),
        ("Orange twist, for garnish", None, None, "Orange twist", True),
        ("Garnish: orange twist", None, None, "orange twist", True),
        ("Zeste d'orange, pour décorer", None, None, "Zeste d'orange", True),
        ("1-1/2 ounces gin", 1.5, "oz", "gin", False),
        ("1-½ oz gin", 1.5, "oz", "gin", False),
        ("1-1½ oz gin", 1, "oz", "gin", False),
        ("1/2-3/4 oz gin", 0.5, "oz", "gin", False),
        ("Lemon slice, to serve", None, None, "Lemon slice", True),
        ("Glaçons, pour servir", None, None, "Glaçons", True),
        ("Garnish with a lemon twist", None, None, "lemon twist", True),
        ("Décorer d'une cerise", None, None, "cerise", True),
        ("Orange peel (garnish)", None, None, "Orange peel", True),
        ("8 mint leaves, plus extra to serve", 8, None, "mint leaves", False),
        ("50ml gin, plus a slice of lemon to garnish", 50, "ml", "gin", False),
        ("1 cherry (optional)", 1, None, "cherry", True),
        ("Glaçons", None, None, "Glaçons", False),
        ("Top up with soda", None, None, "Top up with soda", False),
        ("7-Up", None, None, "7-Up", False),
        ("2 cl", None, None, "2 cl", False),
        ("0 cl gin", None, "cl", "gin", False),
        ("1/0 oz gin", None, None, "1/0 oz gin", False),
    ],
)
def test_parse_line(line: str, quantity: float | None, unit: str | None, name: str, optional: bool):
    parsed = parse_line(line)
    assert (parsed.quantity, parsed.unit, parsed.name, parsed.optional) == (quantity, unit, name, optional)


def test_long_line_is_shortened():
    assert len(parse_line("gin " * 100).name) <= 100
