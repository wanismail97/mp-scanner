"""Carousell connector (HTTP + embedded state parser)."""

from typing import Any, ClassVar

from pydantic import BaseModel

from connectors.base.http import BlockDetector, challenge_page
from connectors.base.http_connector import HttpConnector, Page
from connectors.base.models import NormalizedListing, SearchCriteria
from connectors.carousell.config import METADATA, CarousellConfig
from connectors.carousell.normalizer import normalize_item
from connectors.carousell.parser import parse_search_page
from connectors.carousell.search import search_request


class CarousellConnector(HttpConnector):
    metadata = METADATA
    config_model: ClassVar[type[BaseModel]] = CarousellConfig
    cfg: CarousellConfig

    def block_detector(self) -> BlockDetector:
        return challenge_page

    async def fetch_page(self, term: str, criteria: SearchCriteria, page: int) -> Page:
        url, params = search_request(self.cfg, term, criteria, page)
        result = await self.client.get(url, params=params)
        items = parse_search_page(result.text, self.cfg.base_url)
        return Page(items=items, has_more=False)

    def item_key(self, raw: dict[str, Any]) -> str | None:
        key = raw.get("id") or raw.get("listingId")
        return str(key) if key else None

    async def normalize(self, raw: dict[str, Any]) -> NormalizedListing:
        return normalize_item(raw, self.cfg.base_url, self.cfg.listing_path)
