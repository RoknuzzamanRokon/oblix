"""XML supplier responses as JSON-ready dicts.

OBLIX answers clients in JSON only, so an adapter for an XML supplier converts the body
with `parse_xml_body`. The result has the same shape as `xmltodict.parse` with its
defaults, so code written against xmltodict reads it unchanged:

- each element is a key; repeated elements become a list;
- attributes are "@name" keys (namespace declarations too, e.g. "@xmlns:xsi");
- text of an element that also has attributes or children is under "#text";
- whitespace around text is stripped and an empty element is None.

DTDs are refused, so entity expansion and external entities cannot be used against
OBLIX by a supplier (or anyone in between).
"""

from __future__ import annotations

from typing import Any, NoReturn
from xml.parsers import expat

import httpx

from app.supplier_adapters.base.exceptions import SupplierApiError


class _ForbiddenDtdError(Exception):
    pass


def _forbid(*_: object) -> NoReturn:
    raise _ForbiddenDtdError


def xml_to_dict(content: bytes) -> dict[str, Any]:
    """Raise SupplierApiError for malformed XML or XML with a DTD."""
    root: dict[str, Any] = {}
    # (tag, item, text parts) for every open element.
    stack: list[tuple[str, dict[str, Any], list[str]]] = []

    def start(tag: str, attrs: dict[str, str]) -> None:
        stack.append((tag, {f"@{name}": value for name, value in attrs.items()}, []))

    def end(_tag: str) -> None:
        tag, item, texts = stack.pop()
        text = "".join(texts).strip()
        value: Any
        if item:
            if text:
                item["#text"] = text
            value = item
        else:
            value = text or None
        parent = stack[-1][1] if stack else root
        if tag not in parent:
            parent[tag] = value
        elif isinstance(parent[tag], list):
            parent[tag].append(value)
        else:
            parent[tag] = [parent[tag], value]

    def characters(data: str) -> None:
        if stack:
            stack[-1][2].append(data)

    parser = expat.ParserCreate()  # no namespace processing, like xmltodict
    parser.buffer_text = True
    parser.SetParamEntityParsing(expat.XML_PARAM_ENTITY_PARSING_NEVER)
    parser.StartDoctypeDeclHandler = _forbid
    parser.EntityDeclHandler = _forbid
    parser.ExternalEntityRefHandler = _forbid
    parser.StartElementHandler = start
    parser.EndElementHandler = end
    parser.CharacterDataHandler = characters
    try:
        parser.Parse(content, True)
    except _ForbiddenDtdError as exc:
        raise SupplierApiError("The supplier returned XML with a DTD, which is refused.") from exc
    except expat.ExpatError as exc:
        raise SupplierApiError("The supplier returned invalid XML.") from exc
    return root


def parse_xml_body(response: httpx.Response) -> dict[str, Any]:
    if not response.content.strip():
        raise SupplierApiError(
            "The supplier returned an empty response.", supplier_status=response.status_code
        )
    return xml_to_dict(response.content)
