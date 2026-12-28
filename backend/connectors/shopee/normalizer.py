"""Map a Shopee `item_basic` object to the normalized listing model."""

from decimal import Decimal
from typing import Any

from connectors.base.exceptions import ParseError
from connectors.base.extract import first, to_datetime
from connectors.base.models import NormalizedListing, Seller
from connectors.shopee.config import ShopeeConfig

MARKETPLACE = "shopee"


def _price(raw: dict[str, Any], scale: int) -> Decimal | None:
    value = first(raw, "price", "price_min")
    if isinstance(value, int | float) and value >= 0:
        return (Decimal(str(value)) / scale).quantize(Decimal("0.01"))
    return None


def normalize_item(raw: dict[str, Any], cfg: ShopeeConfig) -> NormalizedListing:
    item_id, shop_id = raw.get("itemid"), raw.get("shopid")
    title = raw.get("name")
    if not item_id or not shop_id or not title:
        raise ParseError("Shopee item without itemid/shopid/name")
    image = raw.get("image")
    condition = raw.get("condition")
    return NormalizedListing(
        marketplace=MARKETPLACE,
        external_id=f"{shop_id}.{item_id}",
        title=str(title),
        price=_price(raw, cfg.price_scale),
        currency=str(raw.get("currency") or "MYR").upper(),
        condition=condition if isinstance(condition, str) else None,
        location=raw.get("shop_location") or None,
        url=f"{cfg.base_url.rstrip('/')}/product/{shop_id}/{item_id}",
        image_url=f"{cfg.image_base_url.rstrip('/')}/{image}" if image else None,
        seller=Seller(name=raw.get("shop_name") or None),
        source_created_at=to_datetime(raw.get("ctime")),
        raw={"itemid": item_id, "shopid": shop_id},
    )
