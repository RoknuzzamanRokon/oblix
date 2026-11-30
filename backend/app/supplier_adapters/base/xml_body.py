"""XML supplier bodies as JSON-ready dicts, and back.

OBLIX answers clients in JSON only, so an adapter for an XML supplier converts the body
with `parse_xml_body`. The result has the same shape as `xmltodict.parse` with its
defaults, so code written against xmltodict reads it unchanged:

- each element is a key; repeated elements become a list;
- attributes are "@name" keys (namespace declarations too, e.g. "@xmlns:xsi");
- text of an element that also has attributes or children is under "#text";
- whitespace around text is stripped and an empty element is None.

`dict_to_xml` goes the other way (like `xmltodict.unparse`), so a client can send an XML
supplier's request as JSON in that same shape. One addition: xmltodict's shape keeps
repeated elements together, so it cannot put another element between them (DOTW's
`<a:condition/><operator/><a:condition/>`). A "#sequence" key holds a list of one-key
objects, written as children in that order where the key stands:

    {"c:condition": {"#sequence": [{"a:condition": {...}}, {"operator": "AND"},
                                   {"a:condition": {...}}]}}

Entity declarations and external entities are refused, so entity expansion and external
entities cannot be used against OBLIX by a supplier (or anyone in between). A DOCTYPE on
its own is allowed (Restel names its DTD in every answer): an external DTD is never
fetched or read.
"""

from __future__ import annotations

import re
from typing import Any, NoReturn
from xml.parsers import expat
from xml.sax.saxutils import escape, quoteattr

import httpx

from app.core.errors import ErrorCode, OblixError
from app.supplier_adapters.base.exceptions import SupplierApiError

# A name, with at most one namespace prefix ("c:condition", "@xmlns:a" for DOTW's
# filters). Still only letters, digits and ._- so a name cannot change the structure.
_NCNAME = r"[A-Za-z_][A-Za-z0-9._-]*"
_XML_NAME = re.compile(rf"{_NCNAME}(?::{_NCNAME})?")


def _invalid(message: str) -> OblixError:
    return OblixError(ErrorCode.VALIDATION_ERROR, message)


def _name(name: str) -> str:
    if not _XML_NAME.fullmatch(name):
        raise _invalid(f"'{name}' is not a valid XML element or attribute name.")
    return name


def _text(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, str | int | float):
        return str(value)
    raise _invalid("XML values must be strings, numbers, booleans, objects or lists.")


def _element(name: str, value: Any, out: list[str]) -> None:
    tag = _name(name)
    if isinstance(value, list):
        for item in value:
            _element(name, item, out)
        return
    if value is None:
        out.append(f"<{tag}/>")
        return
    if not isinstance(value, dict):
        out.append(f"<{tag}>{escape(_text(value))}</{tag}>")
        return
    attrs = "".join(
        f" {_name(key[1:])}={quoteattr(_text(item))}"
        for key, item in value.items()
        if key.startswith("@")
    )
    out.append(f"<{tag}{attrs}>")
    if "#text" in value:
        out.append(escape(_text(value["#text"])))
    for key, item in value.items():
        if key == SEQUENCE:
            _sequence(item, out)
        elif not key.startswith(("@", "#")):
            _element(key, item, out)
    out.append(f"</{tag}>")


SEQUENCE = "#sequence"


def _sequence(items: Any, out: list[str]) -> None:
    """Children in the order given: [{"a": ...}, {"b": ...}, {"a": ...}]."""
    if not isinstance(items, list) or not all(
        isinstance(item, dict) and len(item) == 1 for item in items
    ):
        raise _invalid(f'"{SEQUENCE}" must be a list of objects with one element each.')
    for item in items:
        ((name, value),) = item.items()
        if name.startswith(("@", "#")):
            raise _invalid(f'"{SEQUENCE}" holds elements, not "{name}".')
        _element(name, value, out)


def dict_to_xml(data: dict[str, Any]) -> str:
    """XML text (no declaration) for a dict in xmltodict's shape. Names are checked and
    every value is escaped, so client input cannot change the document's structure.
    Raises a VALIDATION_ERROR OblixError for anything that cannot be XML."""
    out: list[str] = []
    for name, value in data.items():
        _element(name, value, out)
    return "".join(out)


class _ForbiddenEntityError(Exception):
    pass


def _forbid(*_: object) -> NoReturn:
    raise _ForbiddenEntityError


def xml_to_dict(content: bytes) -> dict[str, Any]:
    """Raise SupplierApiError for malformed XML or XML that declares entities."""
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
    # NEVER: the external DTD a DOCTYPE names is not read, so nothing is fetched.
    parser.EntityDeclHandler = _forbid
    parser.ExternalEntityRefHandler = _forbid
    parser.StartElementHandler = start
    parser.EndElementHandler = end
    parser.CharacterDataHandler = characters
    try:
        parser.Parse(content, True)
    except _ForbiddenEntityError as exc:
        raise SupplierApiError(
            "The supplier returned XML that declares entities, which is refused."
        ) from exc
    except expat.ExpatError as exc:
        raise SupplierApiError("The supplier returned invalid XML.") from exc
    return root


def parse_xml_body(response: httpx.Response) -> dict[str, Any]:
    if not response.content.strip():
        raise SupplierApiError(
            "The supplier returned an empty response.", supplier_status=response.status_code
        )
    return xml_to_dict(response.content)
