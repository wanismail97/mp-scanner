"""Marketplace connector interface (blueprint section 5.2)."""

from abc import ABC, abstractmethod
from typing import Any, ClassVar, Protocol, runtime_checkable

from connectors.base.capabilities import ConnectorMetadata
from connectors.base.models import NormalizedListing, SearchCriteria


@runtime_checkable
class MarketplaceConnector(Protocol):
    metadata: ClassVar[ConnectorMetadata]

    async def initialize(self) -> None: ...

    async def health_check(self) -> dict[str, Any]: ...

    async def search(self, criteria: SearchCriteria) -> list[dict[str, Any]]: ...

    async def get_listing(self, listing_ref: str) -> dict[str, Any] | None: ...

    async def normalize(self, raw: dict[str, Any]) -> NormalizedListing: ...

    async def close(self) -> None: ...


class BaseConnector(ABC):
    """Convenience base class. Connectors receive their DB-stored config at construction."""

    metadata: ClassVar[ConnectorMetadata]

    def __init__(self, config: dict[str, Any] | None = None) -> None:
        self.config: dict[str, Any] = dict(config or {})

    async def initialize(self) -> None:
        return None

    @abstractmethod
    async def health_check(self) -> dict[str, Any]: ...

    @abstractmethod
    async def search(self, criteria: SearchCriteria) -> list[dict[str, Any]]: ...

    async def get_listing(self, listing_ref: str) -> dict[str, Any] | None:
        return None

    @abstractmethod
    async def normalize(self, raw: dict[str, Any]) -> NormalizedListing: ...

    async def close(self) -> None:
        return None

    async def __aenter__(self) -> "BaseConnector":
        await self.initialize()
        return self

    async def __aexit__(self, *exc: object) -> None:
        await self.close()
