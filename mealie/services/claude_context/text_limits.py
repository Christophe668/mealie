"""Length limits and text checks shared by everything that stores text written by hand, by Claude or
found on a web page. No Mealie imports, so schemas can use it too."""

import re
from urllib.parse import urlsplit, urlunsplit

MAX_INGREDIENTS = 100
MAX_QUANTITY = 100_000
MAX_NAME = 100  # food, unit, organizer, step title, ingredient section, note title, yield
MAX_RECIPE_NAME = 200
MAX_LINE = 300  # a plain ingredient line, an ingredient note
MAX_TEXT = 5000  # step text, note text, description
MAX_URL = 2000

# C0 control characters other than tab, newline and carriage return; PostgreSQL refuses NUL in text
CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def printable(text: str) -> str:
    """Refuses control characters and turns Windows (CRLF) and old Mac (CR) line ends into newlines."""
    if CONTROL_CHARS.search(text):
        raise ValueError("text must not contain control characters (only tab and line breaks are allowed)")
    return text.replace("\r\n", "\n").replace("\r", "\n")


def web_url(url: str) -> str:
    parts = urlsplit(url)
    if parts.scheme.lower() not in ("http", "https") or not parts.netloc:
        raise ValueError("source_url must be an http or https link")
    return url


def normalise_source_url(url: str) -> str:
    """The form two source URLs are compared in: scheme and host lower-cased, the fragment and a
    trailing "/" dropped, the query string kept (a different query is a different page).

    "HTTPS://Example.com/r/#step-2" and "https://example.com/r" are the same; "…/r?page=2" isn't."""
    parts = urlsplit(url.strip())
    return urlunsplit((parts.scheme.lower(), parts.netloc.lower(), parts.path.rstrip("/"), parts.query, ""))
