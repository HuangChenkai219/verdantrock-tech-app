"""User-triggered Maps URLs from saved IDs; no page retrieval or API calls."""
from pathlib import Path
import re
import sqlite3
from urllib.parse import urlencode
import webbrowser

from .types import ProviderError


def saved_ids(database: Path, limit: int = 20) -> list[str]:
    """List permitted Google identifiers only, never company contents."""
    if not 1 <= limit <= 100:
        raise ProviderError("invalid_stats_limit")
    with sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True) as con:
        return [row[0] for row in con.execute(
            "SELECT source_record_id FROM provider_identifiers WHERE provider='google_places' ORDER BY source_record_id LIMIT ?", (limit,))]


def open_saved_place(database: Path, place_id: str, *, url_only: bool = False) -> dict:
    """Open exactly one official Maps URL after explicit CLI selection.

    Maps Search requires query even when query_place_id is supplied. The fixed
    generic fallback is our text, not a copied Google company name or address.
    Google Maps renders its own content and attribution in the system browser.
    """
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,200}", place_id):
        raise ProviderError("invalid_place_id")
    with sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True) as con:
        if not con.execute("SELECT 1 FROM provider_identifiers WHERE provider='google_places' AND source_record_id=?", (place_id,)).fetchone():
            raise ProviderError("invalid_place_id")
    url = "https://www.google.com/maps/search/?" + urlencode(
        {"api": "1", "query": "Google Maps", "query_place_id": place_id})
    opened = False
    if not url_only:
        try:
            opened = bool(webbrowser.open_new_tab(url))
        except Exception:
            # Browser exceptions can contain command lines or sensitive env data.
            opened = False
    return {"url": url, "browser_open_requested": opened, "places_api_requests": 0,
            "page_contents_retrieved": False, "fallback_is_generic": True}
