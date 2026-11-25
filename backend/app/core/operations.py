"""Supplier operations OBLIX knows how to route. Capabilities refer to these codes."""

from __future__ import annotations

from enum import StrEnum


class SupplierOperation(StrEnum):
    SEARCH = "search"
    AVAILABILITY = "availability"
    BOOKING = "booking"
    CANCEL = "cancel"
    CONTENT = "content"


# Operations that are safe to retry automatically (read-only on the supplier side).
IDEMPOTENT_OPERATIONS = frozenset(
    {SupplierOperation.SEARCH, SupplierOperation.AVAILABILITY, SupplierOperation.CONTENT}
)
