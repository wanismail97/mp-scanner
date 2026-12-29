"""Fake marketplace search: returns a raw JSON payload like a real source would."""

import hashlib
from decimal import Decimal
from typing import Any

from connectors.base.models import SearchCriteria
from connectors.mock.config import MockConfig, MockItem

_CONDITIONS = ("used", "new", "used", "like_new", "used")


def _stable_id(*parts: str) -> str:
    return hashlib.sha256("|".join(parts).encode()).hexdigest()[:16]


def generate_items(term: str, count: int, criteria: SearchCriteria) -> list[MockItem]:
    low = criteria.price_min if criteria.price_min is not None else Decimal("100")
    high = criteria.price_max if criteria.price_max is not None else low * 3
    span = max(high - low, Decimal("1"))
    state = criteria.location.state if criteria.location else None
    items: list[MockItem] = []
    for i in range(count):
        item_id = _stable_id(term.lower(), str(i), *([state.lower()] if state else []))
        price = (low + span * Decimal(i + 1) / Decimal(count + 1)).quantize(Decimal("1"))
        items.append(
            MockItem(
                item_id=item_id,
                name=f"{term} (mock #{i + 1})",
                body=f"Mock listing generated for '{term}'. Not real data.",
                amount=price,
                ccy=criteria.currency,
                state=state,
                cond=_CONDITIONS[i % len(_CONDITIONS)],
                link=f"https://mock.mp-scanner.invalid/item/{item_id}?ref=search",
                seller_name=f"mock-seller-{i + 1}",
            )
        )
    return items


def _matches_term(item: MockItem, terms: list[str]) -> bool:
    if not terms:
        return True
    text = f"{item.name} {item.body or ''}".lower()
    return any(all(tok in text for tok in term.lower().split()) for term in terms)


async def run_search(criteria: SearchCriteria, config: MockConfig) -> dict[str, Any]:
    terms = criteria.query_terms()
    if config.items is not None:
        results = [i for i in config.items if _matches_term(i, terms)][: criteria.max_results]
    else:
        results = []
        for area in criteria.areas():
            batch = [it for t in terms for it in generate_items(t, config.items_per_keyword, area)]
            results.extend(batch[: criteria.max_results])
    return {"status": "ok", "results": [r.model_dump(mode="json") for r in results]}
