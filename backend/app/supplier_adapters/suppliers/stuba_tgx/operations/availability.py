"""OBLIX `availability` -> TravelgateX Hotel-X search, Stuba's access.

    POST {base}/graphql            (base: https://api-shopping.travelgate.com)

The client sends the search variables, as cache-rate-supplier searches:

    {"criteriaSearch": {"checkIn": "2027-01-15", "checkOut": "2027-01-16",
                        "occupancies": [{"paxes": [{"age": 30}, {"age": 30}]}],
                        "hotels": ["354886612", "354886565"], "currency": "SGD",
                        "markets": ["ES"], "language": "en", "nationality": "SG"},
     "settings": {"timeout": 25000},          (optional)
     "filterSearch": {...}}                   (optional)

OBLIX adds settings.client and settings.context, testMode false and timeout 25000 when
not sent, and filterSearch.access = {"includes": [<access>]}. The answer is TravelgateX's
JSON as it is: {"data": {"hotelX": {"search": {"context", "errors", "warnings",
"options": [...]}}}}.

QUERY asks the option fields most clients need. They were checked against the search
host's own schema (GraphQL introspection) and a live search with Stuba's key,
2026-11-30: the published API reference names `market`, but this host only knows
`markets` and refuses the whole query (HTTP 480) for one unknown field. cache-rate-
supplier asks only hotelCode, boardCode, status, rooms.description and price.

- Hotel codes are Stuba's numbers ("354886612"): the part after "#" of a content
  hotelCode ("1007605#354886612").
- 100 hotels per search; bigger searches answer fewer hotels (1000 in one: 375 with
  rates, as 10 x 100: 589). 30 hotels with rates answered about 250 KB.
"""

from __future__ import annotations

from typing import Any

from app.core.operations import SupplierOperation
from app.supplier_adapters.base.adapter import AdapterResult
from app.supplier_adapters.base.connection import ResolvedConnection
from app.supplier_adapters.base.contract import OperationSpec
from app.supplier_adapters.base.exceptions import SupplierAuthError
from app.supplier_adapters.base.http import SupplierHttp
from app.supplier_adapters.suppliers.stuba_tgx.auth import TgxSettings, tgx_settings
from app.supplier_adapters.suppliers.stuba_tgx.request import (
    graphql,
    invalid,
    object_variable,
    variables_object,
)

SPEC = OperationSpec("/graphql", "POST")
VARIABLES = ("criteriaSearch", "settings", "filterSearch")
SETTINGS_DEFAULTS: dict[str, Any] = {"testMode": False, "timeout": 25000}
ACCESS_ERROR = "ACCESS_ERROR"

_PRICE = "currency binding net gross"
QUERY = (
    "query ($criteriaSearch: HotelCriteriaSearchInput, $settings: HotelSettingsInput, "
    "$filterSearch: HotelXFilterSearchInput) { hotelX { search(criteria: $criteriaSearch, "
    "settings: $settings, filterSearch: $filterSearch) { context "
    "errors { code type description } warnings { code type description } "
    "options { id supplierCode accessCode markets hotelCode hotelCodeSupplier hotelName "
    "boardCode boardCodeSupplier paymentType status rateRules remarks "
    "occupancies { id paxes { age } } "
    "rooms { occupancyRefId code description refundable units "
    f"roomPrice {{ price {{ {_PRICE} }} }} }} "
    f"price {{ {_PRICE} }} "
    "cancelPolicy { refundable cancelPenalties { deadline isCalculatedDeadline penaltyType "
    "currency value } } } } } }"
)


def variables(settings: TgxSettings, payload: dict[str, Any]) -> dict[str, Any]:
    variables_object(payload, VARIABLES)
    criteria = payload.get("criteriaSearch")
    if not isinstance(criteria, dict):
        raise invalid("'criteriaSearch' is required and must be an object.")
    search_settings = object_variable(payload, "settings", "client")
    if "context" in search_settings:
        raise invalid("Do not send settings.context: OBLIX sets it from the connection's settings.")
    filter_search = object_variable(payload, "filterSearch", "access")
    return {
        "criteriaSearch": criteria,
        "settings": {
            **SETTINGS_DEFAULTS,
            **search_settings,
            "client": settings.client,
            "context": settings.context,
        },
        "filterSearch": {**filter_search, "access": {"includes": [settings.access]}},
    }


def search_errors(data: Any) -> list[dict[str, Any]]:
    try:
        errors = data["data"]["hotelX"]["search"]["errors"]
    except (KeyError, TypeError):
        return []
    return [e for e in errors if isinstance(e, dict)] if isinstance(errors, list) else []


async def run(
    connection: ResolvedConnection, payload: dict[str, Any], http: SupplierHttp
) -> AdapterResult:
    settings = tgx_settings(connection.auth_config)
    endpoint = connection.endpoint(SupplierOperation.AVAILABILITY)
    data, status = await graphql(
        connection, http, endpoint.url, QUERY, variables(settings, payload)
    )
    if any(error.get("code") == ACCESS_ERROR for error in search_errors(data)):
        raise SupplierAuthError(
            f"TravelgateX: the API key may not use access {settings.access} (ACCESS_ERROR)."
        )
    return AdapterResult(data=data, supplier_status=status)
