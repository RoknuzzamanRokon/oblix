"""Example consuming application: call OBLIX with a client token.

OBLIX_TOKEN=oblix_sandbox_... python scripts/example_client.py
"""

from __future__ import annotations

import os

import httpx

API = os.environ.get("OBLIX_API", "http://127.0.0.1:8000")
TOKEN = os.environ["OBLIX_TOKEN"]

headers = {"Authorization": f"Bearer {TOKEN}"}

with httpx.Client(base_url=API, headers=headers, timeout=60) as http:
    me = http.get("/api/v1/client/me")
    me.raise_for_status()
    print("I am:", me.json()["client_code"], "env:", me.json()["environment"])

    response = http.post(
        "/api/v1/connections/mock/availability",
        json={
            "country_code": "JP",
            "from": "2026-12-01",
            "to": "2026-12-05",
            "hotel_id": ["JP10010549"],
        },
    )
    if response.is_error:
        print("Error:", response.json()["error"])
    else:
        print("Supplier data:", response.json()["data"])
