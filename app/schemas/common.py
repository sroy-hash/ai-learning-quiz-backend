from typing import Generic, TypeVar

from pydantic import BaseModel


T = TypeVar("T")


class Page(BaseModel, Generic[T]):
    """Standard paginated response shape defined in the Backend Team Guide."""

    items: list[T]
    total: int
    page: int
    page_size: int
