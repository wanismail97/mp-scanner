"""Map a Facebook Marketplace listing node to the normalized listing model."""

from typing import Any

from connectors.base.exceptions import ParseError
from connectors.base.extract import first, parse_price, to_datetime
from connectors.base.models import NormalizedListing, Seller

MARKETPLACE = "facebook"


def normalize_item(raw: dict[str, Any], base_url: str) -> NormalizedListing:
    listing_id = raw.get("id")
    title = raw.get("marketplace_listing_title")
    if not listing_id or not title:
        raise ParseError("Facebook listing without id/title")
    price = first(
        raw, "listing_price.amount", "listing_price.formatted_amount", "formatted_price.text"
    )
    city = first(
        raw, "location.reverse_geocode.city", "location.reverse_geocode.city_page.display_name"
    )
    state = first(raw, "location.reverse_geocode.state")
    location = ", ".join(str(p) for p in (city, state) if p) or None
    return NormalizedListing(
        marketplace=MARKETPLACE,
        external_id=str(listing_id),
        title=str(title),
        description=first(raw, "redacted_description.text", "description.text"),
        price=parse_price(price),
        currency=str(first(raw, "listing_price.currency") or "MYR").upper(),
        condition=first(raw, "condition", "listing_condition"),
        location=location,
        url=f"{base_url.rstrip('/')}/marketplace/item/{listing_id}/",
        image_url=first(
            raw, "primary_listing_photo.image.uri", "primary_listing_photo.listing_image.uri"
        ),
        seller=Seller(name=first(raw, "marketplace_listing_seller.name")),
        source_created_at=to_datetime(first(raw, "creation_time")),
        raw={"id": str(listing_id)},
    )
