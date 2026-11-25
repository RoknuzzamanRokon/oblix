"""In-memory container for decrypted secrets."""

from __future__ import annotations

from collections.abc import Iterator, Mapping


class SecretBag(Mapping[str, str]):
    """Decrypted credentials for one supplier call. repr/str never show values."""

    __slots__ = ("_values",)

    def __init__(self, values: dict[str, str]) -> None:
        self._values = dict(values)

    def __getitem__(self, key: str) -> str:
        return self._values[key]

    def __iter__(self) -> Iterator[str]:
        return iter(self._values)

    def __len__(self) -> int:
        return len(self._values)

    def __repr__(self) -> str:
        return f"SecretBag(keys={sorted(self._values)})"

    __str__ = __repr__
