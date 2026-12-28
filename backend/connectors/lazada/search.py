"""Build Lazada catalog requests."""

from typing import Any

from connectors.base.models import SearchCriteria
from connectors.lazada.config import LazadaConfig


def search_request(
    cfg: LazadaConfig, term: str, criteria: SearchCriteria, page: int
) -> tuple[str, dict[str, Any]]:
    params: dict[str, Any] = {"q": term, "page": page, **cfg.extra_params}
    if criteria.price_min is not None or criteria.price_max is not None:
        lo = int(criteria.price_min) if criteria.price_min is not None else ""
        hi = int(criteria.price_max) if criteria.price_max is not None else ""
        params["price"] = f"{lo}-{hi}"
    if cfg.sort:
        params["sort"] = cfg.sort
    return cfg.base_url.rstrip("/") + cfg.catalog_path, params
