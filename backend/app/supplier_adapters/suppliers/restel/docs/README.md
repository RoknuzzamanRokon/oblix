# Restel

Everything OBLIX relies on about Restel's XML service (host `xml.hotelresb2b.com`), and
where each fact came from. The code in the folder above follows this file. When a fact
changes, update this file and the code in the same change.

**Status:** built on 2026-11-30 from two integrations that already work against Restel,
and listed in `BUILTIN_MODULES`. Not yet tried through OBLIX with real credentials.

Never save codigousu, clausu, afiliacio, secacc or usuario here: they belong in the
dashboard (connection > Credentials).

## Sources

| What | Where |
|---|---|
| Availability | `cache-rate-supplier/rateUpdate/restel_rate.py` (`build_request`, `read_error`, `fetch_hotels`) |
| Content | `formatting_api/routes/hotelRawDataCollectionFromSupplier.py` (`fetch_restel_raw`) |
| Hotel list (service 17, not used) | `raw_content_create/supplier/restel/save_hotel_id_in_local_db.py` |
| Error format | live calls with made-up credentials, 2026-11-30 |

No public Restel documentation was found; documentation links: _to add_.

## Environment

| Base URL | Allowed host |
|---|---|
| `https://xml.hotelresb2b.com` | `xml.hotelresb2b.com` |

No separate test host is known. Use the same base URL for sandbox and production
connections, with the account Restel gave for each.

## Authentication

- OBLIX auth type: `custom` (`../auth.py`).
- Credentials per connection: `codigousu`, `clausu`, `afiliacio`, `secacc`, `usuario`
  (sources: `RESTEL_CODIGOUSU`, `RESTEL_CLAUSU`, `RESTEL_AFILIACIO`, `RESTEL_SECACC`,
  `RESTEL_USUARIO`).
- `codigousu`, `clausu`, `afiliacio` and `secacc` are form fields of every call.
- Availability also needs `<afiliacion>` (the afiliacio value) and `<usuario>` inside
  `<parametros>`. OBLIX adds them, and refuses them from the client.
- A wrong `codigousu`, `clausu` or `afiliacio` answers `Identificación Incorrecta`.
- **A wrong `secacc` gives no error**: searches answer without hotels
  (cache-rate-supplier, RUN_RATES.md). The connection test cannot find it either.
- formatting_api also sends a `Cookie` (`RESTEL_COOKIE`, a JSESSIONID). OBLIX does not:
  every call carries the credentials, and the calls above worked without a session.

## Request format

Every call is a form POST (`application/x-www-form-urlencoded`) with the credentials and
the field `xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<peticion><tipo>110</tipo><nombre>...</nombre><agencia>Agencia Prueba</agencia>
<parametros>...</parametros></peticion>
```

**Clients send only `<parametros>`, as JSON in xmltodict's shape**:
`{"parametros": {...}}`. A `null` value is an empty element (`<edades1/>`). OBLIX builds
the XML (names checked, every value escaped) and adds `tipo`, `nombre`, `agencia` and the
defaults the client did not send. `nombre` is sent without accents. OBLIX adds its
elements after the client's ones.

| OBLIX operation | Restel service | `tipo` | Path | `<parametros>` defaults |
|---|---|---|---|---|
| `availability` | availability by hotel list | 110 | `/xml/listen_xml.jsp/api/v1/hotel/availability` | `idioma` 2, `comprimido` 2; `afiliacion`, `usuario` always |
| `content` | hotel information | 15 | `/xml/listen_xml.jsp` | `idioma` 2 |
| connection test | hotel information for `000001` | 15 | `/xml/listen_xml.jsp` | |

- Each path is the one its source uses; both reach the same JSP (made-up credentials got
  the same answer on both).
- formatting_api sends the content request as a GET over `http`, with the credentials in
  the URL. OBLIX posts it over `https`, as cache-rate-supplier does for availability.
- `idioma` 2 is English. `comprimido` 2 is what cache-rate-supplier sends and gets plain
  XML for; its meaning is not documented, so OBLIX keeps it unless the client sends
  another value.

### availability

```json
{
  "parametros": {
    "hotel": "123456#234567",
    "pais": "ES",
    "pais_cliente": "ES",
    "categoria": 0,
    "fechaentrada": "01/15/2027",
    "fechasalida": "01/16/2027",
    "numhab1": 1,
    "paxes1": "1-0",
    "edades1": null,
    "informacion_hotel": 0,
    "tarifas_reembolsables": 1,
    "gastos": 0
  }
}
```

- `hotel`: hotel codes joined with `#`, at most 1750 characters (error 12): 250
  six-character codes. One call of 250 hotels takes 5 to 10 seconds.
- `pais` is required but does not filter: hotels of every country are answered.
- Dates are `MM/DD/YYYY`. `paxes1` is `adults-children`.
- `informacion_hotel` 0 and `gastos` 0 leave out hotel details and cancellation fees:
  the answer is half as big.
- Answer: `{"respuesta": {"param": {"hotls": {"hot": [...]}}}}`. Each `hot` has `cod`
  and `res/pax/hab/reg` rates: `@cod` board (`RO`, `OB` only bed, `BB`), `@prr` price of
  the stay, `@div` currency (`DO` = USD, `EU` = EUR), `@esr` `OK` or `RQ` (on request).

### content

```json
{ "parametros": { "codigo": "123456" } }
```

- Answer: `{"respuesta": {"parametros": {"hotel": {...}}}}`, the same dict formatting_api's
  `fetch_restel_raw` returns.

## Calling OBLIX

A client token with the Availability and Content scopes, of the connection's
environment, in `$OBLIX_TOKEN`. The hotel codes are examples: take real ones from
`s_restel_master`.

Availability:

```bash
curl -s -X POST "http://127.0.0.1:8000/api/v1/connections/restel/availability" \
  -H "Authorization: Bearer $OBLIX_TOKEN" -H "Content-Type: application/json" \
  -d '{"parametros": {"hotel": "123456#234567", "pais": "ES", "pais_cliente": "ES",
                      "categoria": 0, "fechaentrada": "01/15/2027",
                      "fechasalida": "01/16/2027", "numhab1": 1, "paxes1": "1-0",
                      "edades1": null, "informacion_hotel": 0,
                      "tarifas_reembolsables": 1, "gastos": 0}}'
```

- Dates are `MM/DD/YYYY`; `hotel` is codes joined with `#`, at most 1750 characters.

Content (one hotel per call):

```bash
curl -s -X POST "http://127.0.0.1:8000/api/v1/connections/restel/content" \
  -H "Authorization: Bearer $OBLIX_TOKEN" -H "Content-Type: application/json" \
  -d '{"parametros": {"codigo": "123456"}}'
```

## Errors

With accepted credentials, an answer starts with
`<!DOCTYPE respuesta SYSTEM "http://xml.hotelresb2b.com/xml/dtd/res_hotel.dtd">`. OBLIX
reads it without fetching the DTD.

Restel answers HTTP 200 (`text/xml; charset=iso-8859-1`) and reports errors in
`respuesta/param/error` or `respuesta/parametros/error`, either as text or as
`<num_error>` plus `<descripcion>`.

| Restel answer | OBLIX |
|---|---|
| `Identificación Incorrecta` | authentication failed (codigousu, clausu or afiliacio) |
| error 12 (hotel list too long) | returned to the client as it is |
| any other error (unknown hotel, ...) | returned to the client as it is |
| another HTTP status | supplier error with that status |

## Limits

| Limit | Value | Source |
|---|---|---|
| `hotel` list per availability call | 1750 characters (250 codes) | restel_rate.py |
| Calls at the same time | 4 used, 0.1 s apart | restel_rate.py |

## Open questions

- Restel documentation links, a test host, and the meaning of `comprimido`.
- Whether the answer ever echoes the credentials (formatting_api's content answers did
  not show it).
- Whether Restel reads non-ASCII parameter values in a form POST correctly.

## Verification log

| Date | Checked | Result |
|---|---|---|
| 2026-11-30 | Services 15 and 110, form POST over https to both paths, made-up credentials | HTTP 200, `text/xml; charset=iso-8859-1`, `<respuesta><param><error>Identificación Incorrecta</error><id>..</id></param></respuesta>`: as the code expects |
| 2026-11-30 | Both operations and the connection test through the adapter, made-up credentials | authentication failed on all three, as expected |
| 2026-11-30 | Connection test with the real credentials | first refused: the answer starts with `<!DOCTYPE respuesta SYSTEM "http://xml.hotelresb2b.com/xml/dtd/res_hotel.dtd">` (no entity declarations), and OBLIX refused every DTD. `base/xml_body.py` now allows a DOCTYPE and still refuses entity declarations; the DTD is never fetched. Then: success |
