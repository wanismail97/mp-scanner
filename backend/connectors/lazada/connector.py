"""Lazada connector (catalog JSON)."""

from typing import Any, ClassVar

import httpx
from pydantic import BaseModel

from connectors.base.http import BlockDetector, challenge_page
from connectors.base.http_connector import HttpConnector, Page
from connectors.base.models import NormalizedListing, SearchCriteria
from connectors.lazada.config import METADATA, LazadaConfig
from connectors.lazada.normalizer import normalize_item
from connectors.lazada.parser import block_reason, parse_catalog
from connectors.lazada.search import search_request


def _detect(response: httpx.Response, text: str) -> str | None:
    return block_reason(str(response.url), text) or challenge_page(response, text)


class LazadaConnector(HttpConnector):
    metadata = METADATA
    config_model: ClassVar[type[BaseModel]] = LazadaConfig
    cfg: LazadaConfig

    def block_detector(self) -> BlockDetector:
        return _detect

    def extra_headers(self) -> dict[str, str]:
        return {"Accept": "application/json, text/plain, */*"}

    async def fetch_page(self, term: str, criteria: SearchCriteria, page: int) -> Page:
        url, params = search_request(self.cfg, term, criteria, page)
        result = await self.client.get(url, params=params)
        items, has_more = parse_catalog(result.url, result.text)
        return Page(items=items, has_more=has_more)

    def item_key(self, raw: dict[str, Any]) -> str | None:
        return str(raw.get("itemId")) if raw.get("itemId") else None

    async def normalize(self, raw: dict[str, Any]) -> NormalizedListing:
        return normalize_item(raw, self.cfg.base_url)
