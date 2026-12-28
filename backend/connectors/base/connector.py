"""Marketplace connector interface (blueprint section 5.2)."""

from abc import ABC, abstractmethod
from typing import Any, ClassVar, Protocol, runtime_checkable

from pydantic import BaseModel, ValidationError

from connectors.base.capabilities import ConnectorMetadata
from connectors.base.exceptions import ConfigurationError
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
    """Convenience base class.

    Connectors receive their DB-stored config (`connectors.config`) and, for connectors that
    require one, the decrypted session (`connector_sessions`) at construction.
    """

    metadata: ClassVar[ConnectorMetadata]
    # Pydantic model of `connectors.config`; validated by PATCH /connectors/{id}.
    config_model: ClassVar[type[BaseModel] | None] = None

    def __init__(
        self, config: dict[str, Any] | None = None, *, session: dict[str, Any] | None = None
    ) -> None:
        self.config: dict[str, Any] = dict(config or {})
        self.session = session

    @classmethod
    def validate_config(cls, config: dict[str, Any]) -> dict[str, Any]:
        """Return the config with defaults filled in, or raise ConfigurationError."""
        if cls.config_model is None:
            return dict(config)
        try:
            return cls.config_model.model_validate(config).model_dump(mode="json")
        except ValidationError as exc:
            raise ConfigurationError(
                f"Invalid config for {cls.metadata.id}", details={"errors": exc.errors()}
            ) from exc

    @classmethod
    def validate_session(cls, data: dict[str, Any]) -> dict[str, Any]:
        """Check a user-provided session before it is stored. Override in session connectors."""
        raise ConfigurationError(f"Connector {cls.metadata.id} does not use a session")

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
