"""Shopee connector (website JSON search endpoint)."""

from typing import Any, ClassVar

from pydantic import BaseModel

from connectors.base.http import BlockDetector, challenge_page
from connectors.base.http_connector import HttpConnector, Page
from connectors.base.models import NormalizedListing, SearchCriteria
from connectors.shopee.config import METADATA, ShopeeConfig
from connectors.shopee.normalizer import normalize_item
from connectors.shopee.parser import parse_search_response
from connectors.shopee.search import search_request


class ShopeeConnector(HttpConnector):
    metadata = METADATA
    config_model: ClassVar[type[BaseModel]] = ShopeeConfig
    cfg: ShopeeConfig

    def block_detector(self) -> BlockDetector:
        return challenge_page

    async def fetch_page(self, term: str, criteria: SearchCriteria, page: int) -> Page:
        url, params, headers = search_request(self.cfg, term, criteria, page)
        data = await self.client.get_json(url, params=params, headers=headers)
        items, has_more = parse_search_response(data)
        return Page(items=items, has_more=has_more)

    def item_key(self, raw: dict[str, Any]) -> str | None:
        return f"{raw.get('shopid')}.{raw.get('itemid')}"

    async def normalize(self, raw: dict[str, Any]) -> NormalizedListing:
        return normalize_item(raw, self.cfg)
