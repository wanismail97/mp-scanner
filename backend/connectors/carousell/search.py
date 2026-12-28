"""Build Carousell search requests."""

from typing import Any
from urllib.parse import quote

from connectors.base.models import SearchCriteria
from connectors.carousell.config import CarousellConfig


def search_request(
    cfg: CarousellConfig, term: str, criteria: SearchCriteria, page: int
) -> tuple[str, dict[str, Any]]:
    url = cfg.base_url.rstrip("/") + cfg.search_path.format(query=quote(term, safe=""))
    params: dict[str, Any] = dict(cfg.extra_params)
    if cfg.sort_param:
        params[cfg.sort_param] = cfg.sort_newest_value
    if cfg.price_min_param and criteria.price_min is not None:
        params[cfg.price_min_param] = int(criteria.price_min)
    if cfg.price_max_param and criteria.price_max is not None:
        params[cfg.price_max_param] = int(criteria.price_max)
    return url, params
