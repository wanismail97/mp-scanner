from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Query

from core.config import get_settings


@dataclass(frozen=True)
class Pagination:
    page: int
    page_size: int

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size


def pagination(
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int | None, Query(ge=1)] = None,
) -> Pagination:
    s = get_settings()
    size = min(page_size or s.api_default_page_size, s.api_max_page_size)
    return Pagination(page=page, page_size=size)


PaginationDep = Annotated[Pagination, Depends(pagination)]
