"""Read the Shopee search API response."""

from typing import Any

from connectors.base.exceptions import Blocked, ParseError


def parse_search_response(data: Any) -> tuple[list[dict[str, Any]], bool]:
    """Return `(items, has_more)`; raise Blocked on Shopee's anti-bot error codes."""
    if not isinstance(data, dict):
        raise ParseError("Shopee response is not a JSON object")
    error = data.get("error")
    if error not in (None, 0):
        # e.g. 90309999: verification required. Any other non-zero error is treated the same:
        # the endpoint refused the request.
        raise Blocked(
            f"Shopee refused the search (error {error})",
            details={"error": error, "error_msg": data.get("error_msg")},
        )
    if "items" not in data:
        raise ParseError("Shopee response has no 'items' field (API changed?)")
    raw_items = data.get("items") or []
    items: list[dict[str, Any]] = []
    for entry in raw_items:
        if not isinstance(entry, dict):
            continue
        nested = entry.get("item_basic")
        basic: dict[str, Any] = nested if isinstance(nested, dict) else entry
        if basic.get("itemid") and basic.get("shopid"):
            items.append(basic)
    return items, not bool(data.get("nomore", False))
