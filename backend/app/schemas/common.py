"""Shared schema building blocks."""

from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints


class Page[T](BaseModel):
    items: list[T]
    total: int
    page: int
    page_size: int


class PageParams(BaseModel):
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=25, ge=1, le=100)

    @property
    def offset(self) -> int:
        return (self.page - 1) * self.page_size


# Business codes (client_code, supplier_code, profile_code): letters, digits, "_" and "-",
# 2-80 characters, stored upper-case.
CODE_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9_-]{1,79}$"

UpperCode = Annotated[
    str, StringConstraints(strip_whitespace=True, to_upper=True, pattern=CODE_PATTERN)
]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=180)]
