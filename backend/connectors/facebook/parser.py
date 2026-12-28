"""Extract Marketplace listing nodes from Facebook page data.

Search results arrive as GraphQL JSON (`/api/graphql/` responses while scrolling) and as JSON
embedded in the first page (`<script type="application/json">`). Both contain listing objects
with `id` and `marketplace_listing_title`; they are found wherever they are nested.
"""

from typing import Any

from connectors.base.extract import json_scripts, walk_dicts


def listing_nodes(payloads: list[Any], *, skip_sold: bool = True) -> list[dict[str, Any]]:
    seen: set[str] = set()
    out: list[dict[str, Any]] = []
    for payload in payloads:
        for d in walk_dicts(payload):
            title = d.get("marketplace_listing_title")
            listing_id = d.get("id")
            if not isinstance(title, str) or not listing_id:
                continue
            if skip_sold and (d.get("is_sold") or d.get("is_hidden")):
                continue
            key = str(listing_id)
            if key not in seen:
                seen.add(key)
                out.append(d)
    return out


def embedded_payloads(html: str) -> list[Any]:
    return json_scripts(html)


def looks_logged_out(url: str, html: str) -> bool:
    low = url.lower()
    if "/login" in low or "login.php" in low:
        return True
    head = html[:200000]
    return 'name="pass"' in head and ('id="login_form"' in head or 'name="email"' in head)


def is_checkpoint(url: str) -> bool:
    return "/checkpoint" in url.lower()
