"""OBLIX `content` -> TravelgateX Hotel-X hotels (content), Stuba's access.

    POST https://api.travelgatex.com/          (another host than the search)

The client sends the hotels variables:

    {"criteriaHotels": {"hotelCodes": ["1007605#354886612"]}, "language": "en", "token": ""}

Content hotel codes are "<destination>#<Stuba hotel number>"; the number alone (as a
search takes it) answers count 0 and one node with hotelData null (live, 2026-11-30).

OBLIX adds criteriaHotels.access, and language "en" and token "" when not sent. Without
hotelCodes TravelgateX pages through every hotel of the access: send the `token` of one
answer to get the next page; the last page has no token.

QUERY is the one raw_content_create (supplier/tgx_gtr/stuba/raw_file_collection.py)
downloads Stuba's content with. The answer is TravelgateX's JSON as it is:
{"data": {"hotelX": {"hotels": {"token", "count", "edges": [{"node": {"hotelData"}}]}}}}.
"""

from __future__ import annotations

from typing import Any

from app.core.operations import SupplierOperation
from app.supplier_adapters.base.adapter import AdapterResult
from app.supplier_adapters.base.connection import ResolvedConnection
from app.supplier_adapters.base.contract import OperationSpec
from app.supplier_adapters.base.http import SupplierHttp
from app.supplier_adapters.suppliers.stuba_tgx.auth import TgxSettings, tgx_settings
from app.supplier_adapters.suppliers.stuba_tgx.request import (
    graphql,
    invalid,
    object_variable,
    variables_object,
)

CONTENT_BASE_URL = "https://api.travelgatex.com"
SPEC = OperationSpec("/", "POST", default_base_url=CONTENT_BASE_URL)
VARIABLES = ("criteriaHotels", "language", "token")
DEFAULTS: dict[str, Any] = {"language": "en", "token": ""}

_TEXTS = "language text"
QUERY = (
    "query ($criteriaHotels: HotelXHotelListInput!, $language: [Language!], $token: String) "
    "{ hotelX { hotels(criteria: $criteriaHotels, token: $token) { token count edges { node "
    "{ createdAt updatedAt hotelData { hotelCode hotelName categoryCode chainCode "
    "mandatoryFees { duration scope name text price { amount currency } } "
    "giataData { id } "
    "checkIn { schedule { startTime } minAge "
    f"instructions(languages: $language) {{ {_TEXTS} }} "
    f"specialInstructions(languages: $language) {{ {_TEXTS} }} }} "
    "checkOut { schedule { startTime } minAge "
    f"instructions(languages: $language) {{ {_TEXTS} }} "
    f"specialInstructions(languages: $language) {{ {_TEXTS} }} }} "
    "location { address zipCode city country coordinates { latitude longitude } "
    "closestDestination { code available "
    f"texts(languages: $language) {{ text language }} type parent }} }} "
    "contact { email telephone fax web } propertyType { propertyCode name } "
    f"descriptions(languages: $language) {{ type texts {{ {_TEXTS} }} }} "
    "medias { code url } "
    "allAmenities { edges { node { amenityData { code amenityCode } } } } } } } } } }"
)


def variables(settings: TgxSettings, payload: dict[str, Any]) -> dict[str, Any]:
    variables_object(payload, VARIABLES)
    criteria = object_variable(payload, "criteriaHotels", "access")
    language = payload.get("language", "")
    if not isinstance(language, str) and not (
        isinstance(language, list) and all(isinstance(item, str) for item in language)
    ):
        raise invalid("'language' must be a language code or a list of them.")
    if not isinstance(payload.get("token", ""), str):
        raise invalid("'token' must be a string.")
    return {
        **DEFAULTS,
        **{key: payload[key] for key in ("language", "token") if key in payload},
        "criteriaHotels": {**criteria, "access": settings.access},
    }


async def run(
    connection: ResolvedConnection, payload: dict[str, Any], http: SupplierHttp
) -> AdapterResult:
    settings = tgx_settings(connection.auth_config)
    endpoint = connection.endpoint(SupplierOperation.CONTENT)
    data, status = await graphql(
        connection, http, endpoint.url, QUERY, variables(settings, payload)
    )
    return AdapterResult(data=data, supplier_status=status)
