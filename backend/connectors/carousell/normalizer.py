"""Map a raw Carousell listing card to the normalized listing model.

Cards carry either plain fields (`title`, `price`) or display blocks (`belowFold`: a list of
`{component, stringContent}`) from which title, price and condition are read.
"""

import re
from typing import Any

from connectors.base.exceptions import ParseError
from connectors.base.extract import absolute_url, first, parse_price, to_datetime
from connectors.base.models import NormalizedListing, Seller

MARKETPLACE = "carousell"
_PRICE = re.compile(r"^(RM|MYR)\s?[\d,]+(\.\d+)?$|^free$", re.I)
_CONDITION = re.compile(
    r"^(brand new|like new|lightly used|well used|heavily used|used|new)$", re.I
)


def _blocks(raw: dict[str, Any]) -> list[str]:
    out: list[str] = []
    for block in raw.get("belowFold") or []:
        if isinstance(block, dict) and isinstance(block.get("stringContent"), str):
            text = block["stringContent"].strip()
            if text:
                out.append(text)
    return out


def _created(raw: dict[str, Any]) -> Any:
    for block in raw.get("aboveFold") or []:
        if isinstance(block, dict):
            ts = first(block, "timestampContent.seconds.low", "timestampContent.seconds")
            if ts:
                return ts
    return first(raw, "timeCreated", "createdAt", "time_created")


def normalize_item(raw: dict[str, Any], base_url: str, listing_path: str) -> NormalizedListing:
    listing_id = first(raw, "id", "listingId")
    if not listing_id:
        raise ParseError("Carousell listing without an id")
    texts = _blocks(raw)
    price_text = next((t for t in texts if _PRICE.match(t)), None)
    condition = first(raw, "condition") or next((t for t in texts if _CONDITION.match(t)), None)
    title = first(raw, "title") or next(
        (t for t in texts if t not in (price_text, condition)), None
    )
    if not title:
        raise ParseError("Carousell listing without a title")
    url = absolute_url(base_url, first(raw, "url", "listingURL", "listing_url")) or (
        base_url.rstrip("/") + listing_path.format(id=listing_id)
    )
    image = first(
        raw,
        "thumbnailURL",
        "thumbnailUrl",
        "photoUrls.0",
        "photos.0.thumbnailUrl",
        "media.0.photoItem.url",
    )
    price = first(raw, "price", "priceFormatted") or price_text
    return NormalizedListing(
        marketplace=MARKETPLACE,
        external_id=str(listing_id),
        title=str(title),
        description=first(raw, "description"),
        price=parse_price(price),
        currency=str(first(raw, "currency") or "MYR").upper(),
        condition=condition,
        location=first(raw, "location", "meetupLocation"),
        url=url,
        image_url=absolute_url(base_url, image) if isinstance(image, str) else None,
        seller=Seller(name=first(raw, "seller.username", "seller.name", "sellerName")),
        source_created_at=to_datetime(_created(raw)),
        raw={"id": str(listing_id), "source": raw.get("_source", "state")},
    )
