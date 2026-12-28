"""Extract raw listing objects from a Mudah.my search page.

Order of sources: Next.js `__NEXT_DATA__` -> other JSON script blocks (incl. JSON-LD
ItemList/Product) -> listing links in the HTML. A page with none of these is a layout change
(ParseError), while a recognised page without listings is an empty result.
"""

import re
from typing import Any

from connectors.base.exceptions import ParseError
from connectors.base.extract import (
    find_listing_dicts,
    json_ld_products,
    json_scripts,
    links,
    script_json_by_id,
)

ID_KEYS = ("adId", "ad_id", "listId", "list_id", "adID")
TITLE_KEYS = ("subject", "title", "name")
_AD_LINK = r"mudah\.my/.+-\d{5,}\.htm|^/[^?#]+-\d{5,}\.htm"
_NO_RESULTS = re.compile(r"no (ads|results|listings) found|tiada (iklan|keputusan)", re.I)


def parse_search_page(html: str, base_url: str) -> list[dict[str, Any]]:
    next_data = script_json_by_id(html, "__NEXT_DATA__")
    if next_data is not None:
        return find_listing_dicts(next_data, id_keys=ID_KEYS, title_keys=TITLE_KEYS)

    blocks = json_scripts(html)
    items: list[dict[str, Any]] = []
    for block in blocks:
        items.extend(find_listing_dicts(block, id_keys=ID_KEYS, title_keys=TITLE_KEYS))
    if items:
        return items
    products = [p | {"_source": "json-ld"} for b in blocks for p in json_ld_products(b)]
    if products:
        return products

    anchors = links(html, base_url, _AD_LINK)
    if anchors:
        return [{"_source": "html", "url": url, "title": text} for url, text in anchors if text]
    if _NO_RESULTS.search(html):
        return []
    raise ParseError("Mudah.my page has no recognisable listing data (layout changed?)")
