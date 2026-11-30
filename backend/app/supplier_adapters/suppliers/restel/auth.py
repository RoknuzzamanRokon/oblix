"""Restel credentials travel as form fields next to the XML of every call:

    codigousu=..&clausu=..&afiliacio=..&secacc=..&xml=<peticion>...</peticion>

The availability service (110) also needs <afiliacion> and <usuario> inside
<parametros>; OBLIX adds them from the same credentials.

A wrong codigousu, clausu or afiliacio gives "Identificación Incorrecta". A wrong secacc
gives no error at all: searches then answer without hotels (cache-rate-supplier).
"""

from __future__ import annotations

from collections.abc import Mapping

# Credential keys stored per connection (dashboard > connection > Credentials).
CODIGOUSU = "codigousu"
CLAUSU = "clausu"
AFILIACIO = "afiliacio"
SECACC = "secacc"
USUARIO = "usuario"

# <parametros> elements OBLIX fills from the credentials (availability only).
USER_PARAMETROS = ("afiliacion", "usuario")


def form_fields(secrets: Mapping[str, str]) -> dict[str, str]:
    return {
        CODIGOUSU: secrets[CODIGOUSU].strip(),
        CLAUSU: secrets[CLAUSU],
        AFILIACIO: secrets[AFILIACIO].strip(),
        SECACC: secrets[SECACC].strip(),
    }


def user_parametros(secrets: Mapping[str, str]) -> dict[str, str]:
    return {"afiliacion": secrets[AFILIACIO].strip(), "usuario": secrets[USUARIO].strip()}
