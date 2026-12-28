"""Registry of connector implementations available in code."""

from connectors.base.connector import BaseConnector
from connectors.base.exceptions import ConnectorNotFound
from connectors.carousell.connector import CarousellConnector
from connectors.facebook.connector import FacebookConnector
from connectors.lazada.connector import LazadaConnector
from connectors.mock.connector import MockConnector
from connectors.mudah.connector import MudahConnector
from connectors.shopee.connector import ShopeeConnector
from core.config import Settings, get_settings

# Blueprint 13, Phase 4 order: Facebook, Carousell, Mudah, Shopee, Lazada.
_ALL: dict[str, type[BaseConnector]] = {
    cls.metadata.id: cls
    for cls in (
        FacebookConnector,
        CarousellConnector,
        MudahConnector,
        ShopeeConnector,
        LazadaConnector,
        MockConnector,
    )
}


def available_connectors(settings: Settings | None = None) -> dict[str, type[BaseConnector]]:
    settings = settings or get_settings()
    result = dict(_ALL)
    if not settings.enable_mock_connector:
        result.pop("mock", None)
    return result


def get_connector_class(connector_id: str) -> type[BaseConnector]:
    try:
        return available_connectors()[connector_id]
    except KeyError as exc:
        raise ConnectorNotFound(f"Connector '{connector_id}' is not available") from exc
