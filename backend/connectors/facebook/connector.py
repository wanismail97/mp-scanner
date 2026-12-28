"""Facebook Marketplace connector (browser automation with the owner's session)."""

from datetime import UTC, datetime
from typing import Any, ClassVar

from pydantic import BaseModel

from connectors.base.browser import BrowserRuntime
from connectors.base.connector import BaseConnector
from connectors.base.exceptions import (
    Blocked,
    ConfigurationError,
    ConnectorError,
    SessionRequired,
)
from connectors.base.http_connector import health_from_items
from connectors.base.models import NormalizedListing, SearchCriteria
from connectors.facebook.config import METADATA, REQUIRED_COOKIES, FacebookConfig
from connectors.facebook.normalizer import normalize_item
from connectors.facebook.parser import listing_nodes
from connectors.facebook.search import run_search, search_url
from connectors.sessions import parse_cookies


class FacebookConnector(BaseConnector):
    metadata = METADATA
    config_model: ClassVar[type[BaseModel]] = FacebookConfig

    def __init__(
        self, config: dict[str, Any] | None = None, *, session: dict[str, Any] | None = None
    ) -> None:
        super().__init__(config, session=session)
        self.cfg = FacebookConfig.model_validate(self.config)
        self.runtime: BrowserRuntime | None = None

    @classmethod
    def validate_session(cls, data: dict[str, Any]) -> dict[str, Any]:
        cookies = parse_cookies(data.get("cookies", data), default_domain=".facebook.com")
        names = {c.name for c in cookies}
        missing = [n for n in REQUIRED_COOKIES if n not in names]
        if missing:
            raise ConfigurationError(f"Facebook cookies missing: {', '.join(missing)}")
        expiries = [c.expires for c in cookies if c.name in REQUIRED_COOKIES and c.expires]
        out: dict[str, Any] = {"cookies": [c.model_dump() for c in cookies]}
        if expiries:
            out["expires_at"] = datetime.fromtimestamp(min(expiries), tz=UTC).isoformat()
        return out

    def _cookies(self) -> list[dict[str, Any]]:
        cookies = (self.session or {}).get("cookies")
        if not cookies:
            raise SessionRequired(
                "No Facebook session configured (PUT /connectors/facebook/session)"
            )
        return list(cookies)

    async def initialize(self) -> None:
        return None  # the browser starts per search, only when a session exists

    async def close(self) -> None:
        if self.runtime is not None:
            await self.runtime.stop()
            self.runtime = None

    async def search(self, criteria: SearchCriteria) -> list[dict[str, Any]]:
        cookies = self._cookies()
        self.runtime = BrowserRuntime(user_agent=self.cfg.user_agent)
        context = await self.runtime.start(cookies)
        results: list[dict[str, Any]] = []
        seen: set[str] = set()
        try:
            for term in criteria.query_terms():
                page = await context.new_page()
                try:
                    payloads = await run_search(
                        page, self.cfg, search_url(self.cfg, term, criteria)
                    )
                finally:
                    await page.close()
                for node in listing_nodes(payloads, skip_sold=self.cfg.skip_sold):
                    key = str(node["id"])
                    if key not in seen:
                        seen.add(key)
                        results.append(node)
                if len(results) >= criteria.max_results:
                    break
        finally:
            await self.close()
        return results[: criteria.max_results]

    async def health_check(self) -> dict[str, Any]:
        if not (self.session or {}).get("cookies"):
            return {
                "status": "down",
                "reason": "session_required",
                "message": "No session configured",
            }
        try:
            raws = await self.search(
                SearchCriteria(keywords=[self.cfg.health_query], max_results=10)
            )
        except Blocked as exc:
            return {"status": "down", "reason": "blocked", "error": str(exc)}
        except SessionRequired as exc:
            return {"status": "down", "reason": "session_required", "error": str(exc)}
        except ConnectorError as exc:
            return {"status": "down", "reason": "error", "error": f"{type(exc).__name__}: {exc}"}
        return await health_from_items(self, raws, self.cfg.health_query)

    async def normalize(self, raw: dict[str, Any]) -> NormalizedListing:
        return normalize_item(raw, self.cfg.base_url)
