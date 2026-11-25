"""Create demo data through the OBLIX admin API (local development only).

Prerequisites: backend running, an admin account, scripts/mock_supplier.py running.

    python scripts/demo_seed.py --email you@example.com          # prompts for password
    python scripts/demo_seed.py --api http://127.0.0.1:8000 --email ... --password-stdin

Creates supplier MOCK (slug "mock", host 127.0.0.1), clients XCLIENT and YCLIENT, one
sandbox profile each with the mock supplier's demo credentials, and one client token each.
The raw tokens are printed once; store them somewhere safe for your test scripts.
"""

from __future__ import annotations

import argparse
import getpass
import sys
from typing import Any

import httpx

DEMO = {
    "XCLIENT": ("x-user", "x-pass", "XA"),
    "YCLIENT": ("y-user", "y-pass", "YA"),
}


def main() -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--api", default="http://127.0.0.1:8000")
    parser.add_argument("--mock-url", default="http://127.0.0.1:9100")
    parser.add_argument("--email", required=True)
    parser.add_argument("--password-stdin", action="store_true")
    args = parser.parse_args()
    password = sys.stdin.readline().rstrip("\r\n") if args.password_stdin else getpass.getpass()

    with httpx.Client(base_url=args.api, timeout=30) as http:
        login = http.post(
            "/api/v1/admin/auth/login", json={"email": args.email, "password": password}
        )
        login.raise_for_status()
        csrf = {"X-CSRF-Token": login.json()["csrf_token"]}

        def call(method: str, path: str, body: Any = None, ok: tuple[int, ...] = (200, 201)) -> Any:
            res = http.request(method, f"/api/v1/admin{path}", json=body, headers=csrf)
            if res.status_code not in ok:
                raise SystemExit(f"{method} {path} failed: {res.status_code} {res.text}")
            return res.json() if res.content else None

        existing = call("GET", "/suppliers?search=mock")["items"]
        supplier = next((s for s in existing if s["slug"] == "mock"), None)
        if supplier is None:
            supplier = call(
                "POST",
                "/suppliers",
                {
                    "supplier_code": "MOCK",
                    "supplier_name": "OBLIX Mock Supplier",
                    "slug": "mock",
                    "capabilities": [
                        {"capability_code": op}
                        for op in ("availability", "search", "booking", "cancel")
                    ],
                    "allowed_hosts": [{"host": "127.0.0.1", "note": "local mock supplier"}],
                },
            )
        for code, (user, pw, agency) in DEMO.items():
            found = call("GET", f"/clients?search={code}")["items"]
            client = (
                found[0]
                if found
                else call(
                    "POST", "/clients", {"client_code": code, "client_name": f"{code} (demo)"}
                )
            )
            profiles = call(
                "GET", f"/profiles?client_id={client['id']}&supplier_id={supplier['id']}"
            )["items"]
            profile = (
                profiles[0]
                if profiles
                else call(
                    "POST",
                    "/profiles",
                    {
                        "client_id": client["id"],
                        "supplier_id": supplier["id"],
                        "profile_code": f"{code}-MOCK-SANDBOX",
                        "profile_name": f"{code} Mock Sandbox",
                        "environment": "sandbox",
                        "base_url": args.mock_url,
                    },
                )
            )
            call(
                "PUT",
                f"/profiles/{profile['id']}/credentials",
                {
                    "credentials": [
                        {
                            "credential_key": "username",
                            "value": user,
                            "credential_type": "username",
                        },
                        {"credential_key": "password", "value": pw, "credential_type": "password"},
                        {
                            "credential_key": "agency_code",
                            "value": agency,
                            "credential_type": "other",
                        },
                    ]
                },
            )
            token = call(
                "POST",
                f"/clients/{client['id']}/tokens",
                {
                    "token_name": "Demo script",
                    "environment": "sandbox",
                    "scopes": [
                        "connections:read",
                        "ops:availability",
                        "ops:search",
                        "ops:booking",
                        "ops:cancel",
                    ],
                    "expires_in_days": 30,
                },
            )
            print(f"{code}: profile {profile['profile_code']} ready. Token (shown once):")
            print(f"  {token['raw_token']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
