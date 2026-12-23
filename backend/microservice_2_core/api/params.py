from typing import Annotated

from fastapi import Depends, Query

from database.queries import Page
from schemas.pydantic_models import TimeRange

MAX_PAGE_SIZE = 2000

RangeParam = Annotated[TimeRange, Query(alias="range")]
UtcOffsetParam = Annotated[int, Query(ge=-840, le=840, description="Minutos respecto a UTC")]


def _get_search(search: Annotated[str | None, Query(max_length=200)] = None) -> str | None:
    return search and search.strip()


def _get_page(
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=MAX_PAGE_SIZE)] = 20,
) -> Page:
    return Page(page, page_size)


SearchParam = Annotated[str | None, Depends(_get_search)]
PageParam = Annotated[Page, Depends(_get_page)]
