"""Map a raw Mudah.my listing object to the normalized listing model (blueprint 5.5)."""

import re
from typing import Any

from connectors.base.exceptions import ParseError
from connectors.base.extract import absolute_url, first, parse_price, to_datetime
from connectors.base.models import NormalizedListing, Seller

MARKETPLACE = "mudah"
_ID_IN_URL = re.compile(r"-(\d{5,})\.htm")


def normalize_item(raw: dict[str, Any], base_url: str) -> NormalizedListing:
    url = absolute_url(base_url, first(raw, "adUrl", "url", "link", "adLink", "offers.url"))
    ad_id = first(raw, "adId", "ad_id", "listId", "list_id", "adID")
    if ad_id is None and url:
        match = _ID_IN_URL.search(url)
        ad_id = match.group(1) if match else None
    title = first(raw, "subject", "title", "name")
    if not title:
        raise ParseError("Mudah.my listing without a title")
    area = first(raw, "subRegionName", "subregionName", "subarea", "area", "areaName")
    region = first(raw, "regionName", "region", "state", "stateName")
    location = ", ".join(str(p) for p in (area, region) if p and isinstance(p, str)) or None
    image = first(raw, "imageUrl", "image", "thumbnail", "thumbnailUrl", "coverImage", "images.0")
    if isinstance(image, dict):
        image = first(image, "url", "src")
    seller = first(raw, "sellerName", "seller.name", "userName", "accountName")
    return NormalizedListing(
        marketplace=MARKETPLACE,
        external_id=str(ad_id) if ad_id is not None else None,
        title=str(title),
        description=first(raw, "body", "description"),
        price=parse_price(first(raw, "price", "priceValue", "price_value", "offers.price")),
        currency=str(first(raw, "currency", "offers.priceCurrency") or "MYR").upper(),
        condition=first(raw, "condition", "itemCondition", "conditionName"),
        location=location,
        url=url,
        image_url=absolute_url(base_url, image) if isinstance(image, str) else None,
        seller=Seller(name=str(seller) if seller else None),
        source_created_at=to_datetime(first(raw, "listTime", "date", "postedAt", "createdAt")),
        raw={"ad_id": ad_id, "source": raw.get("_source", "next-data")},
    )
