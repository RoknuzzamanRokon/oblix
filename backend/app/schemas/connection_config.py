"""Endpoint and authentication configuration schemas (non-secret)."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from pydantic import BaseModel, Field, StringConstraints

from app.schemas.adapter import AuthSettingOut
from app.supplier_adapters.base.contract import AuthType

EndpointKey = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, to_lower=True, pattern=r"^[A-Za-z][A-Za-z0-9_]{0,99}$"
    ),
]
HttpMethod = Literal["GET", "POST", "PUT", "PATCH", "DELETE"]


class EndpointOverrideIn(BaseModel):
    endpoint_key: EndpointKey
    base_url: str | None = Field(default=None, max_length=500)
    path: str | None = Field(default=None, max_length=500)
    http_method: HttpMethod | None = None
    content_type: str | None = Field(default=None, max_length=100)
    extra_config: dict[str, Any] | None = None


class EndpointOverrideOut(EndpointOverrideIn):
    pass


class EffectiveEndpointOut(BaseModel):
    endpoint_key: str
    url: str
    http_method: str
    content_type: str
    source: str
    extra_config: dict[str, Any]


class EndpointsOut(BaseModel):
    profile_id: int
    base_url: str | None
    endpoints: list[EffectiveEndpointOut]
    overrides: list[EndpointOverrideOut]
    error: str | None = None


class AuthConfigIn(BaseModel):
    auth_type: AuthType
    auth_config: dict[str, str | int | bool] = Field(default_factory=dict)
    token_endpoint: str | None = Field(default=None, max_length=500)


class AuthConfigOut(BaseModel):
    profile_id: int
    auth_type: str
    auth_config: dict[str, Any]
    token_endpoint: str | None
    configured: bool
    allowed_auth_types: list[str]
    allowed_config_keys: list[str]
    required_credentials: list[str]
    # The adapter's described settings (labels, required, format); empty for most.
    settings: list[AuthSettingOut] = Field(default_factory=list)


class ConfigReport(BaseModel):
    profile_id: int
    ready: bool
    adapter_available: bool
    auth_type: str | None
    base_url: str | None
    required_credentials: list[str]
    missing_credentials: list[str]
    supported_operations: list[str]
    problems: list[str]
