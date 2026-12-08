"""Adapter contract schemas (read-only, from code)."""

from __future__ import annotations

from pydantic import BaseModel

from app.supplier_adapters.base.contract import AdapterContract, AuthSetting


class SettingChoiceOut(BaseModel):
    value: str
    description: str


class AuthSettingOut(BaseModel):
    """A non-secret connection setting the adapter reads (auth_config key)."""

    key: str
    label: str
    description: str
    required: bool
    pattern: str | None = None
    default: str | None = None
    # Empty: any value (matching pattern). Otherwise the only values allowed.
    choices: list[SettingChoiceOut] = []

    @classmethod
    def from_setting(cls, s: AuthSetting) -> AuthSettingOut:
        return cls(
            key=s.key,
            label=s.label,
            description=s.description,
            required=s.required,
            pattern=s.pattern,
            default=s.default,
            choices=[SettingChoiceOut(value=c.value, description=c.description) for c in s.choices],
        )


class CredentialRequirementOut(BaseModel):
    key: str
    credential_type: str
    description: str


class OperationSpecOut(BaseModel):
    operation: str
    default_path: str
    http_method: str
    content_type: str
    default_base_url: str | None = None


class AdapterOut(BaseModel):
    slug: str
    display_name: str
    auth_types: list[str]
    default_auth_type: str
    credentials: list[CredentialRequirementOut]
    required_credentials_by_auth: dict[str, list[str]]
    operations: list[OperationSpecOut]
    auth_config_keys: list[str]
    auth_settings: list[AuthSettingOut]
    notes: str

    @classmethod
    def from_contract(cls, c: AdapterContract) -> AdapterOut:
        return cls(
            slug=c.slug,
            display_name=c.display_name,
            auth_types=[a.value for a in c.auth_types],
            default_auth_type=c.default_auth_type.value,
            credentials=[
                CredentialRequirementOut(
                    key=r.key, credential_type=r.credential_type.value, description=r.description
                )
                for r in c.credentials
            ],
            required_credentials_by_auth={
                a.value: list(c.required_credential_keys(a)) for a in c.auth_types
            },
            operations=[
                OperationSpecOut(
                    operation=op.value,
                    default_path=spec.default_path,
                    http_method=spec.http_method,
                    content_type=spec.content_type,
                    default_base_url=spec.default_base_url,
                )
                for op, spec in c.operations.items()
            ],
            auth_config_keys=list(c.config_keys),
            auth_settings=[AuthSettingOut.from_setting(s) for s in c.auth_settings],
            notes=c.notes,
        )
