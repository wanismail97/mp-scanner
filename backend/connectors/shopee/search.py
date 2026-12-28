"""Build Shopee search API requests."""

from typing import Any
from urllib.parse import quote

from connectors.base.models import SearchCriteria
from connectors.shopee.config import ShopeeConfig


def search_request(
    cfg: ShopeeConfig, term: str, criteria: SearchCriteria, page: int
) -> tuple[str, dict[str, Any], dict[str, str]]:
    params: dict[str, Any] = {
        "by": cfg.sort_by,
        "order": "desc",
        "keyword": term,
        "limit": cfg.page_size,
        "newest": (page - 1) * cfg.page_size,
        **cfg.extra_params,
    }
    if criteria.price_min is not None:
        params["price_min"] = int(criteria.price_min)
    if criteria.price_max is not None:
        params["price_max"] = int(criteria.price_max)
    if cfg.send_location_filter and criteria.location and criteria.location.state:
        params["locations"] = criteria.location.state
    headers = {"Referer": f"{cfg.base_url.rstrip('/')}/search?keyword={quote(term)}"}
    return cfg.base_url.rstrip("/") + cfg.search_api_path, params, headers
