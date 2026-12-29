"""Base class for HTTP connectors: query loop, pagination, dedup and the standard health check.

A subclass implements `fetch_page(term, criteria, page)` (one marketplace request -> raw items)
and `item_key(raw)`; parsing and normalisation live in its own parser/normalizer modules.
"""

from abc import abstractmethod
from dataclasses import dataclass
from typing import Any, ClassVar

from pydantic import BaseModel, ConfigDict, Field

from connectors.base.connector import BaseConnector
from connectors.base.exceptions import Blocked, ConnectorError, SessionRequired
from connectors.base.http import BlockDetector, HttpFetcher
from connectors.base.models import SearchCriteria
from core.config import get_settings
from core.logging import get_logger

log = get_logger(__name__)


class HttpConnectorConfig(BaseModel):
    """Settings every HTTP connector accepts in `connectors.config`."""

    model_config = ConfigDict(extra="forbid")

    base_url: str
    user_agent: str | None = None
    request_timeout_seconds: float = Field(default=20.0, gt=0, le=120)
    min_request_interval_seconds: float = Field(default=3.0, ge=0, le=120)
    request_retries: int = Field(default=1, ge=0, le=5)
    max_pages: int = Field(default=2, ge=1, le=20)
    health_query: str = "iphone"


@dataclass
class Page:
    items: list[dict[str, Any]]
    has_more: bool


class HttpConnector(BaseConnector):
    config_model: ClassVar[type[BaseModel]] = HttpConnectorConfig

    def __init__(
        self, config: dict[str, Any] | None = None, *, session: dict[str, Any] | None = None
    ) -> None:
        super().__init__(config, session=session)
        self.cfg = self.validated()
        self.http: HttpFetcher | None = None

    def validated(self) -> Any:
        assert self.config_model is not None
        return self.config_model.model_validate(self.config)

    def block_detector(self) -> BlockDetector | None:
        return None

    def extra_headers(self) -> dict[str, str]:
        return {}

    async def initialize(self) -> None:
        if self.http is None:
            self.http = HttpFetcher(
                self.metadata.id,
                user_agent=self.cfg.user_agent or get_settings().connector_user_agent,
                timeout_seconds=self.cfg.request_timeout_seconds,
                min_interval_seconds=self.cfg.min_request_interval_seconds,
                retries=self.cfg.request_retries,
                headers=self.extra_headers(),
                block_detector=self.block_detector(),
            )

    async def close(self) -> None:
        if self.http is not None:
            await self.http.aclose()
            self.http = None

    @property
    def client(self) -> HttpFetcher:
        if self.http is None:
            raise RuntimeError("Connector not initialized")
        return self.http

    @abstractmethod
    async def fetch_page(self, term: str, criteria: SearchCriteria, page: int) -> Page: ...

    @abstractmethod
    def item_key(self, raw: dict[str, Any]) -> str | None: ...

    async def search(self, criteria: SearchCriteria) -> list[dict[str, Any]]:
        return await self._search(criteria, self.cfg.max_pages)

    async def _search(self, criteria: SearchCriteria, max_pages: int) -> list[dict[str, Any]]:
        await self.initialize()
        seen: set[str] = set()
        results: list[dict[str, Any]] = []
        # A marketplace without a location filter returns the same results for every area.
        by_area = self.metadata.capabilities.supports_location_filter
        areas = criteria.areas() if by_area else [criteria]
        for area in areas:
            found = 0
            for term in area.query_terms():
                for page_no in range(1, max_pages + 1):
                    page = await self.fetch_page(term, area, page_no)
                    added = 0
                    for raw in page.items:
                        key = self.item_key(raw)
                        if key and key in seen:
                            continue
                        if found + added >= criteria.max_results:
                            break
                        if key:
                            seen.add(key)
                        results.append(raw)
                        added += 1
                    found += added
                    # Stop when a page brings nothing new (also guards against an ignored page
                    # param).
                    if not page.has_more or added == 0 or found >= criteria.max_results:
                        break
                if found >= criteria.max_results:
                    break
        log.info(
            "connector_search_done",
            connector_id=self.metadata.id,
            terms=len(criteria.query_terms()),
            areas=len(areas),
            items=len(results),
            requests=self.client.requests_made,
        )
        return results

    async def health_check(self) -> dict[str, Any]:
        """One real search request; ready only if listings were parsed and normalized."""
        try:
            raws = await self._search(
                SearchCriteria(keywords=[self.cfg.health_query], max_results=10), max_pages=1
            )
        except Blocked as exc:
            return {"status": "down", "reason": "blocked", "error": str(exc)}
        except SessionRequired as exc:
            return {"status": "down", "reason": "session_required", "error": str(exc)}
        except ConnectorError as exc:
            return {"status": "down", "reason": "error", "error": f"{type(exc).__name__}: {exc}"}
        return await health_from_items(self, raws, self.cfg.health_query)


async def health_from_items(
    connector: BaseConnector, raws: list[dict[str, Any]], query: str
) -> dict[str, Any]:
    if not raws:
        return {
            "status": "degraded",
            "reason": "no_listings_parsed",
            "query": query,
            "message": "Search returned no listings; the page layout may have changed.",
        }
    valid = 0
    for raw in raws:
        try:
            await connector.normalize(raw)
            valid += 1
        except Exception:  # counted below; details are in scan_errors during real scans
            continue
    status = "ready" if valid else "degraded"
    out: dict[str, Any] = {"status": status, "query": query, "parsed": len(raws), "valid": valid}
    if not valid:
        out["reason"] = "normalize_failed"
    return out
