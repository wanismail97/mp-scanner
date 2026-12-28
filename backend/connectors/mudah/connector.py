"""Mudah.my connector (HTTP + structured-data parser)."""

from typing import Any, ClassVar

from pydantic import BaseModel

from connectors.base.http import BlockDetector, challenge_page
from connectors.base.http_connector import HttpConnector, Page
from connectors.base.models import NormalizedListing, SearchCriteria
from connectors.mudah.config import METADATA, MudahConfig
from connectors.mudah.normalizer import normalize_item
from connectors.mudah.parser import parse_search_page
from connectors.mudah.search import search_request


class MudahConnector(HttpConnector):
    metadata = METADATA
    config_model: ClassVar[type[BaseModel]] = MudahConfig
    cfg: MudahConfig

    def block_detector(self) -> BlockDetector:
        return challenge_page

    async def fetch_page(self, term: str, criteria: SearchCriteria, page: int) -> Page:
        url, params = search_request(self.cfg, term, criteria, page)
        result = await self.client.get(url, params=params)
        items = parse_search_page(result.text, self.cfg.base_url)
        return Page(items=items, has_more=bool(items))

    def item_key(self, raw: dict[str, Any]) -> str | None:
        key = raw.get("adId") or raw.get("ad_id") or raw.get("listId") or raw.get("url")
        return str(key) if key else None

    async def normalize(self, raw: dict[str, Any]) -> NormalizedListing:
        return normalize_item(raw, self.cfg.base_url)
