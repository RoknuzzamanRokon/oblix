# Roibos (Juniper web service)

Everything OBLIX relies on about Roibos's Juniper XML web service, and where each fact
came from. The code in the folder above follows this file. When a fact changes, update
this file and the code in the same change.

**Status:** built on 2026-11-30 from two integrations that already work against Roibos,
and listed in `BUILTIN_MODULES`. Not yet tried through OBLIX with real credentials.

Never save the credentials here: they belong in the dashboard (connection >
Credentials).

## Sources

| What | Where |
|---|---|
| Availability | `cache-rate-supplier/rateUpdate/roiboshotel_rate.py` (`build_request`, `fetch_hotels`), `RUN_RATES.md` |
| Content | `formatting_api/routes/hotelRawDataCollectionFromSupplier.py` (`fetch_roiboshotel_raw`, `_parse_roibos_response`) |
| Hotel list (not used by OBLIX) | `raw_content_create/supplier/juniperhotel/roiboshotel/raw_hotel_collection_into_db_follow_supplier_prtfolio.py` (HotelPortfolio; hotel codes are `JPCode`) |
| Juniper API documentation | https://api-edocs.ejuniper.com/api/jp/hotel-api (rendered by script: it could not be read on 2026-11-30, so no fact here comes from it) |
| Error format, compression, Login position | live calls with made-up credentials, 2026-11-30 |

## Environment

| Use | URL | Allowed host |
|---|---|---|
| Live (connection base URL) | `https://juniper-xmlcredit.roibos.com` | `juniper-xmlcredit.roibos.com` |

- Availability: `/webservice/jp/operations/availtransactions.asmx`; content:
  `/webservice/jp/operations/staticdatatransactions.asmx`. Both on the same host, so the
  base URL is the host only.
- The sources call content over `http://`; `https://` answers the same (checked live).
- No IP whitelist: it works from a PC too (RUN_RATES.md). The host has IPv4 only.

## Authentication

- OBLIX auth type: `custom` (`../auth.py`).
- Credentials per connection: `email`, `password` (source: `ROIBOS_EMAIL`,
  `ROIBOS_PASSWORD`).
- They travel inside every request as `<Login Password=".." Email=".."/>`, the first
  child of the request element. No token, no login call.
- Without Login: `JP_LOGIN` "XML seems to be incomplete. Login header was expected".
  Login after the other children is accepted too (checked live).
- Wrong login: HTTP 200, `<Error Code="INVALID_USER_OR_PASSWORD" Text=" Login fails -
  Invalid user or password"/>`. cache-rate-supplier tries a refused login 3 times before
  it stops; OBLIX reports it at once.
- The connection test asks the content of hotel code `0`: only a wrong login (or an HTTP
  error) fails it.

## Request format

Every call is a SOAP 1.1 POST (`Content-Type: text/xml;charset=UTF-8`, `SOAPAction:
"http://www.juniper.es/webservice/2007/<Method>"`) of
`<soapenv:Envelope><soapenv:Body><Method xmlns="http://www.juniper.es/webservice/2007/">
<MethodRQ>...</MethodRQ></Method></soapenv:Body></soapenv:Envelope>`.

**Clients send only the request element, as JSON in xmltodict's shape**, without
`Login`: attributes are `@name` keys, repeated elements are lists, text next to
attributes is `#text`. OBLIX adds Login as the first child, the defaults below when they
are not sent, the method element and the SOAP envelope; names are checked and every
value is escaped. The answer is the response element as JSON in the same shape, without
the envelope.

| OBLIX operation | Juniper method | Client sends | Answer | OBLIX adds when not sent |
|---|---|---|---|---|
| `availability` | HotelAvail | `{"HotelAvailRQ": {...}}` | `{"AvailabilityRS": {...}}` | `@Version` "1.1", `@Language` "En", `AdvancedOptions` (ShowHotelInfo false, ShowOnlyBestPriceCombination false, TimeOut 20000) |
| `content` | HotelContent | `{"HotelContentRQ": {...}}` | `{"ContentRS": {...}}` | `@Version` "1", `@Language` "en" |

**Juniper asks for compressed answers**: without `Accept-Encoding: gzip` every call
answers the error `COMPRESSION` ("Please add the 'Accept-Encoding: gzip, deflate'
header"). OBLIX always sends it.

### availability

```json
{
  "HotelAvailRQ": {
    "Paxes": { "Pax": [{ "@IdPax": "1", "Age": 30 }, { "@IdPax": "2", "Age": 30 }] },
    "HotelRequest": {
      "SearchSegmentsHotels": {
        "SearchSegmentHotels": { "@Start": "2027-01-15", "@End": "2027-01-16" },
        "CountryOfResidence": "BD",
        "HotelCodes": { "HotelCode": ["JP046300", "JP046301"] }
      },
      "RelPaxesDist": {
        "RelPaxDist": { "RelPaxes": { "RelPax": [{ "@IdPax": "1" }, { "@IdPax": "2" }] } }
      }
    }
  }
}
```

- One room of 2 adults (cache-rate-supplier): two `Pax` in `Paxes`, both named in one
  `RelPaxDist`.
- `AdvancedOptions` is added whole only when the client sends none. A client that sends
  its own sends all of it: `ShowOnlyBestPriceCombination` true makes a search of several
  hotels answer only the cheapest option of each (RO or BB, never both; 100 hotels: 71
  options in all). `TimeOut` (ms) is how long Juniper waits for its own suppliers (500
  hotels: 8000 gave 332 with rates, 20000 gave 365).
- Up to **500** hotel codes (501: `REQ_PRACTICE`), but big searches answer fewer hotels
  (the same 1000: 2 x 500 gave 556 with rates, 5 x 200: 654, 10 x 100: 718). 100 per
  search takes about 5-7 s (up to 35 s with 8 at the same time) and answers about 1.2
  MB. Set the connection's timeout to 60 s.
- Answer: `AvailabilityRS.Results.HotelResult[]` with `@Code` and
  `HotelOptions.HotelOption[]`: `@Status` (`OK` bookable, `RQ` on request), `Board`
  (`@Type` `SA` room only, `AD` bed and breakfast, `MP`, `PC`, `TI`; the text differs per
  hotel), `Prices.Price` (`@Currency`, `TotalFixAmounts` `@Nett` / `@Gross`),
  `HotelRooms.HotelRoom[].Name`.

### content

```json
{ "HotelContentRQ": { "HotelContentList": { "Hotel": { "@Code": "JP046300" } } } }
```

- Answer: `ContentRS.Contents.HotelContent`. formatting_api counts a `HotelContent` with
  only attributes (`@Code`, `@JPCode`) as "no data found" and reads the reason in
  `ContentRS.Warnings`.

## Calling OBLIX

A client token with the Availability and Content scopes, of the connection's
environment, in `$OBLIX_TOKEN`. The hotel codes are examples: take real ones from
`s_roiboshotel_master`.

Availability:

```bash
curl -s -X POST "http://127.0.0.1:8000/api/v1/connections/roiboshotel/availability" \
  -H "Authorization: Bearer $OBLIX_TOKEN" -H "Content-Type: application/json" \
  -d '{"HotelAvailRQ": {
         "Paxes": {"Pax": [{"@IdPax": "1", "Age": 30}, {"@IdPax": "2", "Age": 30}]},
         "HotelRequest": {
           "SearchSegmentsHotels": {
             "SearchSegmentHotels": {"@Start": "2027-01-15", "@End": "2027-01-16"},
             "CountryOfResidence": "BD",
             "HotelCodes": {"HotelCode": ["JP046300", "JP046301"]}},
           "RelPaxesDist": {"RelPaxDist": {"RelPaxes": {"RelPax": [{"@IdPax": "1"}, {"@IdPax": "2"}]}}}}}}'
```

- Only the `HotelAvailRQ` element, as JSON: `@name` keys are attributes. OBLIX adds the
  Login and the SOAP envelope.
- 100 hotels per search is best; at most 500.

Content (one hotel per call):

```bash
curl -s -X POST "http://127.0.0.1:8000/api/v1/connections/roiboshotel/content" \
  -H "Authorization: Bearer $OBLIX_TOKEN" -H "Content-Type: application/json" \
  -d '{"HotelContentRQ": {"HotelContentList": {"Hotel": {"@Code": "JP046300"}}}}'
```

## Errors

Juniper answers HTTP 200 for its own errors: `<Errors><Error Code=".." Text=".."/>
</Errors>` inside the response element.

| Roibos answer | OBLIX |
|---|---|
| `INVALID_USER_OR_PASSWORD` | authentication failed: email or password |
| `NO_AVAIL_FOUND` (no availability), `JP_SEARCH_ACCOMMODATION` (none of the codes is known; unknown codes next to known ones are left out), `JP_SEARCH_BOOKDATE` (past check-in), `REQ_PRACTICE` (e.g. more than 500 codes), any other code | returned to the client as it is |
| HTTP 500 SOAP fault | supplier error "Roibos refused the request: <faultstring>" (first 500 characters) |
| HTTP 400 (XML that cannot be read; OBLIX always sends well-formed XML), 401 / 403, 429, other | supplier error / authentication failed / rate limit / supplier error with the status |
| An answer without the response element | supplier error |

## Limits

| Limit | Value | Source |
|---|---|---|
| Hotel codes per search | 500 (API); 100 used | roiboshotel_rate.py |
| Searches at the same time | 8 used; 4 gave 39 a minute, 8: 68, 16: 76, 24: 130 with about 5% fewer hotels; no errors | roiboshotel_rate.py, RUN_RATES.md |
| Answer size | OBLIX refuses answers over 10 MB; 100 hotels answered about 1.2 MB | OBLIX settings, roiboshotel_rate.py |

## Open questions

- Juniper's default for `ShowOnlyBestPriceCombination` when a client's own
  `AdvancedOptions` leaves it out.
- Whether Juniper checks the order of the request element's children (Login was accepted
  last; a request with a wrong login cannot show more).
- When Juniper answers a SOAP fault (not seen yet).

## Verification log

| Date | Checked | Result |
|---|---|---|
| 2026-11-30 | HotelAvail and HotelContent over https, made-up login | HTTP 200, `INVALID_USER_OR_PASSWORD` in AvailabilityRS / ContentRS. Without gzip: `COMPRESSION`. Without Login: `JP_LOGIN`. Login last or an unknown element: still `INVALID_USER_OR_PASSWORD`. Broken XML: HTTP 400, empty body |
| 2026-11-30 | Both operations and the connection test through the adapter and OBLIX's HTTP client, made-up login | authentication failed: email or password, as expected |
