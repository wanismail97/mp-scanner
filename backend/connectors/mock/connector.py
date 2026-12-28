"""Mock marketplace connector used for development and tests."""

import asyncio
from typing import Any, ClassVar

from connectors.base.capabilities import ConnectorMetadata
from connectors.base.connector import BaseConnector
from connectors.base.exceptions import ConfigurationError, ConnectorUnavailable
from connectors.base.models import NormalizedListing, SearchCriteria
from connectors.mock.config import METADATA, MockConfig
from connectors.mock.normalizer import normalize_item
from connectors.mock.parser import parse_search_payload
from connectors.mock.search import run_search

# Failure counters per config identity, so `fail_times` survives connector re-instantiation
# within one worker process (each job builds a fresh connector).
_failures: dict[str, int] = {}


class MockConnector(BaseConnector):
    metadata: ClassVar[ConnectorMetadata] = METADATA

    def __init__(
        self, config: dict[str, Any] | None = None, *, session: dict[str, Any] | None = None
    ) -> None:
        super().__init__(config, session=session)
        self._cfg: MockConfig | None = None

    async def initialize(self) -> None:
        try:
            self._cfg = MockConfig.from_dict(self.config)
        except ValueError as exc:
            raise ConfigurationError(f"Invalid mock config: {exc}") from exc

    @property
    def cfg(self) -> MockConfig:
        if self._cfg is None:
            raise ConfigurationError("Connector not initialized")
        return self._cfg

    async def health_check(self) -> dict[str, Any]:
        if not self.cfg.healthy:
            return {"status": "down", "message": "Mock connector configured as unhealthy"}
        return {"status": "ready", "message": "Mock connector OK (test data only)"}

    async def search(self, criteria: SearchCriteria) -> list[dict[str, Any]]:
        cfg = self.cfg
        if cfg.delay_seconds:
            await asyncio.sleep(cfg.delay_seconds)
        if cfg.fail_times:
            key = str(sorted(self.config.items(), key=lambda kv: kv[0]))
            seen = _failures.get(key, 0)
            if seen < cfg.fail_times:
                _failures[key] = seen + 1
                if cfg.fail_retryable:
                    raise ConnectorUnavailable(f"Simulated failure {seen + 1}/{cfg.fail_times}")
                raise ConfigurationError("Simulated permanent failure")
        payload = await run_search(criteria, cfg)
        return parse_search_payload(payload)

    async def get_listing(self, listing_ref: str) -> dict[str, Any] | None:
        for item in self.cfg.items or []:
            if item.item_id == listing_ref:
                return {**item.model_dump(mode="json"), "mock": True}
        return None

    async def normalize(self, raw: dict[str, Any]) -> NormalizedListing:
        return normalize_item(raw)
