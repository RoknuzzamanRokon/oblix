"""Helpers for PATCH semantics and change tracking in audit metadata."""

from __future__ import annotations

from typing import Any


def apply_changes(obj: object, data: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Set attributes that differ; return {field: {"from": old, "to": new}}."""
    changes: dict[str, dict[str, Any]] = {}
    for field, new in data.items():
        old = getattr(obj, field)
        if old != new:
            setattr(obj, field, new)
            changes[field] = {"from": old, "to": new}
    return changes
