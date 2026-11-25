"""Admin authentication schemas."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class LoginRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=1, max_length=1024)


class AdminMe(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    full_name: str
    status: str
    roles: list[str]
    permissions: list[str]
    last_login_at: datetime | None


class LoginResponse(BaseModel):
    admin: AdminMe
    csrf_token: str
    expires_at: datetime


class RoleOut(BaseModel):
    name: str
    description: str | None
    permissions: list[str]


class AdminSummary(BaseModel):
    id: int
    email: str
    full_name: str
    status: str
    roles: list[str]
    last_login_at: datetime | None
    created_at: datetime
