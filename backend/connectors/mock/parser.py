"""Parse the fake marketplace payload into raw item dicts."""

from typing import Any

from connectors.base.exceptions import ParseError
from connectors.mock.config import MockItem


def parse_search_payload(payload: dict[str, Any]) -> list[dict[str, Any]]:
    if payload.get("status") != "ok" or not isinstance(payload.get("results"), list):
        raise ParseError("Unexpected mock payload", details={"keys": sorted(payload)})
    items: list[dict[str, Any]] = []
    for entry in payload["results"]:
        item = MockItem.model_validate(entry)
        items.append({**item.model_dump(mode="json"), "mock": True})
    return items
