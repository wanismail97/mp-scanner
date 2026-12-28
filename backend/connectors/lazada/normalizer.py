"""Map a Lazada `listItems` entry to the normalized listing model."""

from typing import Any

from connectors.base.exceptions import ParseError
from connectors.base.extract import absolute_url, first, parse_price
from connectors.base.models import NormalizedListing, Seller

MARKETPLACE = "lazada"


def normalize_item(raw: dict[str, Any], base_url: str) -> NormalizedListing:
    item_id, title = raw.get("itemId"), raw.get("name")
    if not item_id or not title:
        raise ParseError("Lazada item without itemId/name")
    image = first(raw, "image", "thumbs.0.image")
    return NormalizedListing(
        marketplace=MARKETPLACE,
        external_id=str(item_id),
        title=str(title),
        description=first(raw, "description.0")
        if isinstance(raw.get("description"), list)
        else None,
        price=parse_price(first(raw, "price", "priceShow")),
        currency="MYR",
        condition=None,
        location=raw.get("location") or None,
        url=absolute_url(base_url, raw.get("itemUrl") or raw.get("productUrl")),
        image_url=absolute_url(base_url, image) if isinstance(image, str) else None,
        seller=Seller(name=raw.get("sellerName") or None),
        raw={"itemId": str(item_id), "sellerId": raw.get("sellerId")},
    )
