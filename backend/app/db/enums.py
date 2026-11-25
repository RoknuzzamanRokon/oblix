"""String enums stored as VARCHAR (portable; validated in the application layer)."""

from __future__ import annotations

from enum import StrEnum


class AdminStatus(StrEnum):
    ACTIVE = "active"
    DISABLED = "disabled"
