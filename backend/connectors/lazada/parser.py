"""Read Lazada's catalog JSON."""

import json
from typing import Any

from connectors.base.exceptions import Blocked, ParseError
from connectors.base.extract import get_path

_PUNISH_MARKERS = ("punish", "x5secdata", "rgv587_flag", "_____tmd_____")


def block_reason(url: str, text: str) -> str | None:
    low_url, head = url.lower(), text[:5000].lower()
    for marker in _PUNISH_MARKERS:
        if marker in low_url or marker in head:
            return f"slider CAPTCHA ({marker})"
    return None


def parse_catalog(url: str, text: str) -> tuple[list[dict[str, Any]], bool]:
    reason = block_reason(url, text)
    if reason:
        raise Blocked(f"Lazada requires verification: {reason}", details={"url": url})
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ParseError("Lazada catalog did not return JSON (layout changed?)") from exc
    mods = get_path(data, "mods")
    if not isinstance(mods, dict):
        raise ParseError("Lazada response has no 'mods' (API changed?)")
    items = [i for i in mods.get("listItems") or [] if isinstance(i, dict) and i.get("itemId")]
    total = get_path(data, "mainInfo.totalResults")
    page = get_path(data, "mainInfo.page")
    size = get_path(data, "mainInfo.pageSize")
    try:
        has_more = int(page) * int(size) < int(total)
    except (TypeError, ValueError):
        has_more = bool(items)
    return items, has_more
