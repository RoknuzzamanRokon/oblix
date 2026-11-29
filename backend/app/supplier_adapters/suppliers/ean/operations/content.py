"""OBLIX `content` -> Rapid Content, property content.

    GET {base}/v3/properties/content?language=en-US&supply_source=expedia&property_id=...

The client sends {"property_id": ["1234"]} (a list repeats the parameter). `language`
(en-US) and `supply_source` (expedia) are added when not sent, as formatting_api's
fetch_ean_raw asks. The answer is Rapid's JSON, keyed by property id, as it is; an
unknown property gives {}.
"""

from __future__ import annotations

from typing import Any

from app.core.operations import SupplierOperation
from app.supplier_adapters.base.adapter import AdapterResult
from app.supplier_adapters.base.connection import ResolvedConnection
from app.supplier_adapters.base.contract import OperationSpec
from app.supplier_adapters.base.http import SupplierHttp
from app.supplier_adapters.suppliers.ean.request import get

SPEC = OperationSpec("/v3/properties/content", "GET")
DEFAULTS = {"language": "en-US", "supply_source": "expedia"}


async def run(
    connection: ResolvedConnection, payload: dict[str, Any], http: SupplierHttp
) -> AdapterResult:
    endpoint = connection.endpoint(SupplierOperation.CONTENT)
    return await get(connection, http, endpoint.url, {**DEFAULTS, **payload})
