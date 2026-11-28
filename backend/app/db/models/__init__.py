"""Import every model module here so Alembic autogenerate sees all tables."""

from app.db.base import Base
from app.db.models.audit import AuditLog
from app.db.models.client import Client
from app.db.models.connection_config import SupplierAuthConfig, SupplierEndpointConfig
from app.db.models.connection_test import ConnectionTestLog
from app.db.models.credential import SupplierCredential
from app.db.models.iam import (
    AdminSession,
    AdminUser,
    AdminUserRole,
    Permission,
    Role,
    RolePermission,
)
from app.db.models.profile import SupplierApiProfile
from app.db.models.request_log import ClientRequestLog
from app.db.models.supplier import Supplier, SupplierAllowedHost, SupplierCapability
from app.db.models.token import ClientApiToken

__all__ = [
    "AdminSession",
    "AdminUser",
    "AdminUserRole",
    "AuditLog",
    "Base",
    "Client",
    "ClientApiToken",
    "ClientRequestLog",
    "ConnectionTestLog",
    "Permission",
    "Role",
    "RolePermission",
    "Supplier",
    "SupplierAllowedHost",
    "SupplierApiProfile",
    "SupplierAuthConfig",
    "SupplierCapability",
    "SupplierCredential",
    "SupplierEndpointConfig",
]
