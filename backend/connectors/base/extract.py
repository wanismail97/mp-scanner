"""Helpers for reading listing data out of marketplace pages.

Marketplace pages usually embed their data as JSON (Next.js `__NEXT_DATA__`, JSON-LD,
`window.x = {...}` assignments, `application/json` script blocks). Connectors look for that
structured data first and fall back to HTML only when needed.
"""

import json
import re
from collections.abc import Iterable, Iterator
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from typing import Any
from urllib.parse import urljoin

from selectolax.lexbor import LexborHTMLParser as HTMLParser

MALAYSIA_STATES: tuple[str, ...] = (
    "Johor",
    "Kedah",
    "Kelantan",
    "Melaka",
    "Negeri Sembilan",
    "Pahang",
    "Perak",
    "Perlis",
    "Pulau Pinang",
    "Sabah",
    "Sarawak",
    "Selangor",
    "Terengganu",
    "Kuala Lumpur",
    "Labuan",
    "Putrajaya",
)

_STATE_ALIASES = {
    "penang": "Pulau Pinang",
    "malacca": "Melaka",
    "wp kuala lumpur": "Kuala Lumpur",
    "w.p. kuala lumpur": "Kuala Lumpur",
    "kl": "Kuala Lumpur",
    "wp labuan": "Labuan",
    "wp putrajaya": "Putrajaya",
    "n. sembilan": "Negeri Sembilan",
}

_NUMBER = re.compile(r"\d[\d,\s\u00a0\u202f]*(?:\.\d+)?")
_FREE = re.compile(r"\b(free|percuma)\b", re.IGNORECASE)


def parse_price(value: Any) -> Decimal | None:
    """`"RM 1,234.50"`, `"MYR1 200"`, `1234`, `"RM10 - RM20"` (first value), `"Free"` -> 0."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, int | float | Decimal):
        return Decimal(str(value)) if value >= 0 else None
    text = str(value).strip()
    if not text:
        return None
    if _FREE.search(text):
        return Decimal(0)
    match = _NUMBER.search(text)
    if not match:
        return None
    digits = re.sub(r"[,\s\u00a0\u202f]", "", match.group(0))
    try:
        return Decimal(digits)
    except InvalidOperation:
        return None


def canonical_state(text: str | None) -> str | None:
    """Return the Malaysian state named in `text`, if any."""
    if not text:
        return None
    low = text.lower()
    for alias, state in _STATE_ALIASES.items():
        if re.search(rf"\b{re.escape(alias)}\b", low):
            return state
    for state in MALAYSIA_STATES:
        if state.lower() in low:
            return state
    return None


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def to_datetime(value: Any) -> datetime | None:
    """Unix seconds / milliseconds or an ISO-8601 string."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, int | float):
        seconds = value / 1000 if value > 10_000_000_000 else value
        try:
            return datetime.fromtimestamp(seconds, tz=UTC)
        except (OverflowError, OSError, ValueError):
            return None
    text = str(value).strip()
    if text.isdigit():
        return to_datetime(int(text))
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


def absolute_url(base: str, href: Any) -> str | None:
    if not href or not isinstance(href, str):
        return None
    text: str = href.strip()
    if text.startswith("//"):
        return "https:" + text
    return urljoin(base, text)


def get_path(obj: Any, path: str) -> Any:
    """`get_path(d, "a.b.0.c")`; returns None when any step is missing."""
    cur = obj
    for part in path.split("."):
        if isinstance(cur, dict):
            cur = cur.get(part)
        elif isinstance(cur, list) and part.isdigit() and int(part) < len(cur):
            cur = cur[int(part)]
        else:
            return None
        if cur is None:
            return None
    return cur


def first(obj: dict[str, Any], *paths: str) -> Any:
    """First non-empty value among dotted `paths`."""
    for p in paths:
        value = get_path(obj, p)
        if value not in (None, "", [], {}):
            return value
    return None


def walk_dicts(obj: Any) -> Iterator[dict[str, Any]]:
    """Every dict nested anywhere inside `obj` (depth-first, iterative)."""
    stack = [obj]
    while stack:
        cur = stack.pop()
        if isinstance(cur, dict):
            yield cur
            stack.extend(reversed(list(cur.values())))
        elif isinstance(cur, list):
            stack.extend(reversed(cur))


def _loads(text: str | None) -> Any:
    if not text:
        return None
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return None


def script_json_by_id(html: str, element_id: str) -> Any:
    node = HTMLParser(html).css_first(f"script#{element_id}")
    return _loads(node.text(deep=True)) if node else None


def json_scripts(html: str) -> list[Any]:
    """All parseable `<script type="application/json">` and JSON-LD blocks."""
    out: list[Any] = []
    for node in HTMLParser(html).css("script"):
        kind = (node.attributes.get("type") or "").lower()
        if kind in ("application/json", "application/ld+json"):
            data = _loads(node.text(deep=True))
            if data is not None:
                out.append(data)
    return out


def assigned_json(html: str, name: str) -> Any:
    """Parse `name = {...}` / `name={...}` assigned in an inline script."""
    for match in re.finditer(rf"{re.escape(name)}\s*=\s*", html):
        start = match.end()
        if start < len(html) and html[start] in "{[":
            try:
                value, _ = json.JSONDecoder().raw_decode(html, start)
                return value
            except json.JSONDecodeError:
                continue
    return None


def links(html: str, base: str, pattern: str) -> list[tuple[str, str]]:
    """`(absolute href, text)` for every `<a>` whose href matches `pattern`."""
    rx = re.compile(pattern)
    seen: set[str] = set()
    out: list[tuple[str, str]] = []
    for node in HTMLParser(html).css("a[href]"):
        href = node.attributes.get("href") or ""
        if not rx.search(href):
            continue
        url = absolute_url(base, href)
        if url and url not in seen:
            seen.add(url)
            out.append((url, node.text(deep=True, separator=" ", strip=True)))
    return out


def dedupe(items: Iterable[dict[str, Any]], key: str) -> list[dict[str, Any]]:
    seen: set[str] = set()
    out: list[dict[str, Any]] = []
    for item in items:
        k = str(item.get(key) or "")
        if k and k in seen:
            continue
        if k:
            seen.add(k)
        out.append(item)
    return out


def find_listing_dicts(
    data: Any, *, id_keys: tuple[str, ...], title_keys: tuple[str, ...]
) -> list[dict[str, Any]]:
    """Dicts nested in `data` that carry both an id-like and a title-like key.

    Nested matches inside an already matched dict (e.g. a seller object) are skipped.
    """
    found: list[dict[str, Any]] = []
    stack: list[Any] = [data]
    while stack:
        cur = stack.pop()
        if isinstance(cur, dict):
            has_id = any(cur.get(k) not in (None, "") for k in id_keys)
            has_title = any(isinstance(cur.get(k), str) and cur.get(k) for k in title_keys)
            if has_id and has_title:
                found.append(cur)
                continue
            stack.extend(reversed(list(cur.values())))
        elif isinstance(cur, list):
            stack.extend(reversed(cur))
    return found


def json_ld_products(data: Any) -> list[dict[str, Any]]:
    """schema.org Product / Offer entries (e.g. inside an ItemList)."""
    out: list[dict[str, Any]] = []
    for d in walk_dicts(data):
        kind = d.get("@type")
        kinds = kind if isinstance(kind, list) else [kind]
        if "Product" in kinds and d.get("name"):
            out.append(d)
    return out
