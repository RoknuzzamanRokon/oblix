"""A tiny fake supplier API for local end-to-end testing of OBLIX.

    python scripts/mock_supplier.py            # listens on http://127.0.0.1:9100

Accepts HTTP Basic auth for two demo agencies and returns agency-specific data so you
can see that each OBLIX client reaches the supplier with its own credentials.

    x-user / x-pass   agency XA
    y-user / y-pass   agency YA
"""

from __future__ import annotations

import base64
import secrets
from typing import Any

from fastapi import FastAPI, Header, HTTPException

ACCOUNTS = {"x-user": ("x-pass", "XA"), "y-user": ("y-pass", "YA")}

app = FastAPI(title="OBLIX Mock Supplier")


def _agency(authorization: str | None, agency_header: str | None) -> str:
    if not authorization or not authorization.startswith("Basic "):
        raise HTTPException(401, "missing credentials")
    try:
        user, _, password = base64.b64decode(authorization[6:]).decode().partition(":")
    except ValueError as exc:
        raise HTTPException(401, "bad credentials") from exc
    expected = ACCOUNTS.get(user)
    if not expected or not secrets.compare_digest(expected[0], password):
        raise HTTPException(401, "bad credentials")
    if agency_header != expected[1]:
        raise HTTPException(403, "agency mismatch")
    return expected[1]


@app.get("/ping")
def ping(
    authorization: str | None = Header(None), x_agency_code: str | None = Header(None)
) -> dict[str, str]:
    return {"status": "ok", "agency": _agency(authorization, x_agency_code)}


@app.post("/availability")
def availability(
    body: dict[str, Any],
    authorization: str | None = Header(None),
    x_agency_code: str | None = Header(None),
) -> dict[str, Any]:
    agency = _agency(authorization, x_agency_code)
    hotels = body.get("hotel_id") or ["DEMO-1"]
    return {
        "agency": agency,
        "currency": "USD",
        "hotels": [
            {"hotel_id": h, "available": True, "price": 100 if agency == "XA" else 120}
            for h in hotels
        ],
    }


@app.post("/search")
def search(
    body: dict[str, Any],
    authorization: str | None = Header(None),
    x_agency_code: str | None = Header(None),
) -> dict[str, Any]:
    return {"agency": _agency(authorization, x_agency_code), "results": [], "query": body}


@app.post("/bookings")
def booking(
    body: dict[str, Any],
    authorization: str | None = Header(None),
    x_agency_code: str | None = Header(None),
) -> dict[str, Any]:
    agency = _agency(authorization, x_agency_code)
    return {"agency": agency, "booking_ref": f"{agency}-{secrets.token_hex(4).upper()}"}


@app.post("/cancellations")
def cancel(
    body: dict[str, Any],
    authorization: str | None = Header(None),
    x_agency_code: str | None = Header(None),
) -> dict[str, Any]:
    return {"agency": _agency(authorization, x_agency_code), "cancelled": body.get("booking_ref")}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=9100)
