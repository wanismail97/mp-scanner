"""Build Mudah.my search requests (query, region, price, page)."""

from typing import Any
from urllib.parse import quote

from connectors.base.models import SearchCriteria
from connectors.mudah.config import MudahConfig


def region_for(cfg: MudahConfig, criteria: SearchCriteria) -> str:
    state = criteria.location.state if criteria.location else None
    if state:
        for name, slug in cfg.regions.items():
            if name.lower() == state.lower():
                return slug
    return cfg.default_region


def search_request(
    cfg: MudahConfig, term: str, criteria: SearchCriteria, page: int
) -> tuple[str, dict[str, Any]]:
    path = cfg.search_path.format(region=quote(region_for(cfg, criteria)), query=quote(term))
    params: dict[str, Any] = {cfg.query_param: term, **cfg.extra_params}
    if cfg.page_param and page > 1:
        params[cfg.page_param] = page
    if cfg.price_min_param and criteria.price_min is not None:
        params[cfg.price_min_param] = int(criteria.price_min)
    if cfg.price_max_param and criteria.price_max is not None:
        params[cfg.price_max_param] = int(criteria.price_max)
    return cfg.base_url.rstrip("/") + path, params
