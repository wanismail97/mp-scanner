"""Map a raw mock item to the normalized listing model."""

from datetime import datetime
from decimal import Decimal
from typing import Any

from connectors.base.models import Coordinates, NormalizedListing, Seller
from connectors.mock.config import METADATA


def normalize_item(raw: dict[str, Any]) -> NormalizedListing:
    location = ", ".join(p for p in (raw.get("area"), raw.get("state")) if p) or None
    coords = (
        Coordinates(lat=raw["lat"], lon=raw["lon"])
        if raw.get("lat") is not None and raw.get("lon") is not None
        else None
    )
    posted = raw.get("posted_at")
    return NormalizedListing(
        marketplace=METADATA.marketplace_id,
        external_id=raw["item_id"],
        title=raw["name"],
        description=raw.get("body"),
        price=Decimal(str(raw["amount"])) if raw.get("amount") is not None else None,
        currency=raw.get("ccy") or "MYR",
        condition=raw.get("cond"),
        location=location,
        coordinates=coords,
        url=raw.get("link"),
        image_url=raw.get("photo"),
        seller=Seller(name=raw.get("seller_name"), rating=raw.get("seller_score")),
        source_created_at=datetime.fromisoformat(posted) if posted else None,
        raw={"mock": True, "item_id": raw["item_id"]},
    )
