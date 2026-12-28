"""Extract raw listing cards from a Carousell search page.

Sources, in order: `window.initialState = {...}`, `__NEXT_DATA__`, JSON script blocks, then
`/p/...` links in the HTML.
"""

import re
from typing import Any

from connectors.base.exceptions import ParseError
from connectors.base.extract import (
    assigned_json,
    find_listing_dicts,
    json_scripts,
    links,
    script_json_by_id,
    walk_dicts,
)

_LINK = r"/p/[^/?#]*?(\d{6,})/?(?:[?#]|$)"
_NO_RESULTS = re.compile(r"no results found|couldn.t find any|tiada hasil", re.I)


def _cards(data: Any) -> list[dict[str, Any]]:
    cards: list[dict[str, Any]] = []
    for d in walk_dicts(data):
        card = d.get("listingCard")
        if isinstance(card, dict) and card.get("id"):
            cards.append(card)
    if cards:
        return cards
    found = find_listing_dicts(data, id_keys=("id", "listingId"), title_keys=("title",))
    with_blocks = [
        d for d in walk_dicts(data) if d.get("id") and isinstance(d.get("belowFold"), list)
    ]
    return found or with_blocks


def parse_search_page(html: str, base_url: str) -> list[dict[str, Any]]:
    recognised = False
    for data in (
        assigned_json(html, "window.initialState"),
        script_json_by_id(html, "__NEXT_DATA__"),
    ):
        if data is not None:
            recognised = True
            cards = _cards(data)
            if cards:
                return cards
    for block in json_scripts(html):
        cards = _cards(block)
        if cards:
            return cards
    anchors = links(html, base_url, _LINK)
    if anchors:
        out = []
        for url, text in anchors:
            match = re.search(_LINK, url)
            if match and text:
                out.append({"_source": "html", "id": match.group(1), "title": text, "url": url})
        if out:
            return out
    if recognised or _NO_RESULTS.search(html):
        return []
    raise ParseError("Carousell page has no recognisable listing data (layout changed?)")
