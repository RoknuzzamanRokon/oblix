/**
 * Request bodies the Playground builds for each supplier, in the supplier's own shape (the
 * same examples as postman/Oblix.postman_collection.json). The hotel ids, dates and guests
 * come from the form; every other value is an example the admin can change in the body.
 */

export type Operation = "availability" | "content";

export const OPERATIONS: Operation[] = ["availability", "content"];

/** What the form asks for. Dates are YYYY-MM-DD. */
export type Stay = {
  ids: string[];
  checkIn: string;
  checkOut: string;
  nights: number;
  rooms: number;
  adults: number;
};

export type Template = {
  build: (stay: Stay) => Record<string, unknown>;
  /** The supplier takes one hotel per call: only the first id is sent. */
  single?: boolean;
  /** The body uses the dates and guests. */
  stay?: boolean;
  notes?: string[];
};

export type SupplierTemplate = {
  slug: string;
  name: string;
  /** Where real hotel ids come from, and their form. */
  codes: string;
  operations: Partial<Record<Operation, Template>>;
};

/** A number when the id is all digits (no leading zero), else the id as it is. */
const num = (id: string): number | string => (/^(0|[1-9]\d{0,14})$/.test(id) ? Number(id) : id);
const each = <T>(count: number, make: (index: number) => T): T[] => Array.from({ length: count }, (_, i) => make(i));
const first = (ids: string[]): string => ids[0] ?? "";
/** One item as itself, several as a list: how XML suppliers take repeated elements. */
const oneOrList = <T>(items: T[]): T | T[] => (items.length === 1 ? items[0] : items);

function mdy(iso: string): string {
  const [y, m, d] = iso.split("-");
  return `${m}/${d}/${y}`;
}

function dmy(iso: string): string {
  const [y, m, d] = iso.split("-");
  return `${d}.${m}.${y}`;
}

const master = (slug: string) => `Hotel ids from s_${slug}_master.`;

export const SUPPLIERS: SupplierTemplate[] = [
  {
    slug: "hotelbeds",
    name: "Hotelbeds",
    codes: master("hotelbeds"),
    operations: {
      availability: {
        stay: true,
        build: (s) => ({
          stay: { checkIn: s.checkIn, checkOut: s.checkOut },
          occupancies: [{ rooms: s.rooms, adults: s.adults, children: 0 }],
          hotels: { hotel: s.ids.map(num) },
        }),
        notes: ["Up to 2,000 hotel codes per search.", "A test key has 50 requests a day; every call counts."],
      },
      content: {
        build: (s) => ({ hotelCodes: s.ids.map(num), language: "ENG" }),
        notes: ["Hotelbeds asks that content is downloaded in batches and stored, not fetched for every search."],
      },
    },
  },
  {
    slug: "agoda",
    name: "Agoda",
    codes: master("agoda"),
    operations: {
      availability: {
        stay: true,
        build: (s) => ({
          waitTime: 20,
          criteria: {
            propertyIds: s.ids.map(num),
            checkIn: s.checkIn,
            checkOut: s.checkOut,
            rooms: s.rooms,
            adults: s.rooms * s.adults,
            children: 0,
            language: "en-us",
            currency: "USD",
          },
          features: { extra: ["rateDetail", "content"] },
        }),
        notes: [
          "Up to 100 propertyIds; with more than 30 Agoda answers only the cheapest room of each hotel.",
          "adults is the total for all rooms. Keep waitTime below the connection timeout.",
        ],
      },
      content: {
        single: true,
        build: (s) => ({ mhotel_id: num(first(s.ids)) }),
        notes: ["Agoda answers XML; OBLIX returns it as JSON."],
      },
    },
  },
  {
    slug: "ratehawkhotel",
    name: "RateHawk",
    codes: master("ratehawkhotel"),
    operations: {
      availability: {
        stay: true,
        build: (s) => ({
          checkin: s.checkIn,
          checkout: s.checkOut,
          residency: "AE",
          currency: "USD",
          language: "en",
          guests: each(s.rooms, () => ({ adults: s.adults })),
          timeout: 20,
          ids: s.ids,
        }),
        notes: ["Up to 300 ids.", "Keep timeout below the connection timeout; one search takes about 25 s."],
      },
      content: {
        single: true,
        build: (s) => ({ id: first(s.ids), language: "en" }),
      },
    },
  },
  {
    slug: "tourmindhotel",
    name: "Tourmind",
    codes: master("tourmindhotel"),
    operations: {
      availability: {
        stay: true,
        build: (s) => ({
          CheckIn: s.checkIn,
          CheckOut: s.checkOut,
          HotelCodes: s.ids.map(num),
          Nationality: "AE",
          PaxRooms: [{ Adults: s.adults, ChildrenAges: [], RoomCount: s.rooms }],
          Timeout: 6000,
        }),
        notes: [
          "Up to 200 HotelCodes. Timeout is in milliseconds.",
          "The first answer often misses rates: ask again a few minutes later for the lowest price.",
        ],
      },
      content: {
        build: (s) => ({ HotelIds: s.ids.map(num), Lang: "en-US" }),
      },
    },
  },
  {
    slug: "ebookinghotel",
    name: "eBookingCenter",
    codes: master("ebookinghotel"),
    operations: {
      availability: {
        stay: true,
        build: (s) => ({
          checkIn: s.checkIn,
          checkOut: s.checkOut,
          occupancy: {
            rooms: each(s.rooms, () => ({ adults: String(s.adults), childrenAges: [] })),
            leaderNationality: 533,
          },
          sellingChannel: "B2B",
          accommodation: s.ids.map(num),
          language: "en_GB",
        }),
        notes: ["Up to 200 accommodation ids; 200 take about 20 s.", "Content is not built for this supplier."],
      },
    },
  },
  {
    slug: "goglobal",
    name: "GoGlobal",
    codes: master("goglobal"),
    operations: {
      availability: {
        stay: true,
        build: (s) => ({
          Main: {
            "@Currency": "USD",
            SortOrder: 1,
            Nationality: "ES",
            Hotels: { HotelId: s.ids.map(num) },
            ArrivalDate: s.checkIn,
            Nights: s.nights,
            Rooms: { Room: { "@Adults": s.adults, "@RoomCount": s.rooms, "@ChildCount": 0 } },
          },
        }),
        notes: ["Only <Main>, as JSON: @name keys are attributes. OBLIX builds the SOAP request.", "Up to 500 HotelId."],
      },
      content: {
        single: true,
        build: (s) => ({ Main: { InfoHotelId: num(first(s.ids)), InfoLanguage: "en" } }),
      },
    },
  },
  {
    slug: "ean",
    name: "EAN (Expedia Rapid)",
    codes: master("ean"),
    operations: {
      availability: {
        stay: true,
        build: (s) => ({
          checkin: s.checkIn,
          checkout: s.checkOut,
          occupancy: oneOrList(each(s.rooms, () => String(s.adults))),
          currency: "USD",
          country_code: "BD",
          language: "en-US",
          sales_channel: "website",
          sales_environment: "hotel_only",
          supply_source: "expedia",
          rate_plan_count: 10,
          property_id: s.ids,
        }),
        notes: ["OBLIX sends it to Rapid as a GET query string; a list repeats the parameter.", "Up to 250 property_id."],
      },
      content: {
        build: (s) => ({ property_id: s.ids }),
      },
    },
  },
  {
    slug: "restel",
    name: "Restel",
    codes: master("restel"),
    operations: {
      availability: {
        stay: true,
        build: (s) => ({
          parametros: {
            hotel: s.ids.join("#"),
            pais: "ES",
            pais_cliente: "ES",
            categoria: 0,
            fechaentrada: mdy(s.checkIn),
            fechasalida: mdy(s.checkOut),
            numhab1: s.rooms,
            paxes1: `${s.adults}-0`,
            edades1: null,
            informacion_hotel: 0,
            tarifas_reembolsables: 1,
            gastos: 0,
          },
        }),
        notes: ["Dates are MM/DD/YYYY; hotel is the codes joined with #, at most 1750 characters.", "pais is the hotels' country."],
      },
      content: {
        single: true,
        build: (s) => ({ parametros: { codigo: first(s.ids) } }),
      },
    },
  },
  {
    slug: "mgholiday",
    name: "MG Holiday (MG Bedbank)",
    codes: master("mgholiday"),
    operations: {
      availability: {
        stay: true,
        build: (s) => ({
          Rooms: { Room: each(s.rooms, (i) => ({ RoomNo: i + 1, NoOfAdults: String(s.adults), NoOfChild: "0" })) },
          Nationality: "BD",
          Country: "SG",
          City: "SG-SIN",
          CheckIn: s.checkIn,
          CheckOut: s.checkOut,
          Hotels: { Code: s.ids },
          Currency: "SGD",
          AvailFlag: true,
        }),
        notes: [
          "One city per search: set Country and City in the body to the city of these hotels.",
          "100 hotels answer about 10 MB; OBLIX accepts answers up to 30 MB.",
        ],
      },
      content: {
        single: true,
        build: (s) => ({ HotelCode: first(s.ids) }),
      },
    },
  },
  {
    slug: "tbohotel",
    name: "TBO Holidays",
    codes: master("tbohotel"),
    operations: {
      availability: {
        stay: true,
        build: (s) => ({
          CheckIn: s.checkIn,
          CheckOut: s.checkOut,
          HotelCodes: s.ids.join(","),
          GuestNationality: "BD",
          PreferredCurrencyCode: "USD",
          PaxRooms: each(s.rooms, () => ({ Adults: String(s.adults) })),
          Filters: { Refundable: "all", NoOfRooms: 0, MealType: "All" },
        }),
        notes: ["HotelCodes is one string, codes joined with a comma; TBO recommends 100 per search.", "TBO answers only whitelisted IP addresses."],
      },
      content: {
        build: (s) => ({ Hotelcodes: s.ids.join(",") }),
        notes: ["Note the spelling Hotelcodes."],
      },
    },
  },
  {
    slug: "stuba-tgx",
    name: "Stuba-TGX",
    codes: "Hotel ids from s_stuba_master: searches take the hotel number, content the <destination>#<number> form.",
    operations: {
      availability: {
        stay: true,
        build: (s) => ({
          criteriaSearch: {
            checkIn: s.checkIn,
            checkOut: s.checkOut,
            occupancies: each(s.rooms, () => ({ paxes: each(s.adults, () => ({ age: 30 })) })),
            hotels: s.ids,
            currency: "SGD",
            markets: ["ES"],
            language: "en",
            nationality: "SG",
          },
        }),
        notes: ["Only the GraphQL variables; OBLIX sends the query.", "100 hotels per search; one search takes 10 to 12 s."],
      },
      content: {
        build: (s) => ({ criteriaHotels: { hotelCodes: s.ids } }),
        notes: ["Hotel codes in the <destination>#<number> form, e.g. 1007605#354886612."],
      },
    },
  },
  {
    slug: "paximumhotel",
    name: "Paximum",
    codes: master("paximumhotel"),
    operations: {
      availability: {
        stay: true,
        build: (s) => ({
          Products: s.ids,
          roomCriteria: each(s.rooms, () => ({ adult: s.adults })),
          nationality: "BD",
          checkIn: s.checkIn,
          night: s.nights,
          currency: "USD",
        }),
        notes: ["Up to 1000 hotels per search.", 'For only the cheapest offer of each hotel add "getOnlyBestOffers": true.'],
      },
      content: {
        single: true,
        build: (s) => ({ product: first(s.ids) }),
      },
    },
  },
  {
    slug: "travelrobothotel",
    name: "Travelrobot (Booking Agora)",
    codes: master("travelrobothotel"),
    operations: {
      availability: {
        stay: true,
        build: (s) => ({
          filter: {
            Hotels: s.ids.map((id) => ({ HotelCode: id })),
            CheckInDate: dmy(s.checkIn),
            CheckOutDate: dmy(s.checkOut),
            NationalityCode: "IQ",
            Rooms: each(s.rooms, () => ({ Paxes: [{ Count: s.adults, PaxType: 0 }] })),
          },
        }),
        notes: ["Dates are dd.MM.yyyy.", "At most 100 hotels per search; 100 hotels answer about 10 MB."],
      },
      content: {
        single: true,
        build: (s) => ({ request: { ProductCode: first(s.ids) } }),
      },
    },
  },
  {
    slug: "roiboshotel",
    name: "Roibos (Juniper)",
    codes: master("roiboshotel"),
    operations: {
      availability: {
        stay: true,
        build: (s) => {
          const pax = (room: number, i: number) => String(room * s.adults + i + 1);
          return {
            HotelAvailRQ: {
              Paxes: { Pax: each(s.rooms * s.adults, (i) => ({ "@IdPax": String(i + 1), Age: 30 })) },
              HotelRequest: {
                SearchSegmentsHotels: {
                  SearchSegmentHotels: { "@Start": s.checkIn, "@End": s.checkOut },
                  CountryOfResidence: "BD",
                  HotelCodes: { HotelCode: s.ids },
                },
                RelPaxesDist: {
                  RelPaxDist: oneOrList(
                    each(s.rooms, (room) => ({ RelPaxes: { RelPax: each(s.adults, (i) => ({ "@IdPax": pax(room, i) })) } })),
                  ),
                },
              },
            },
          };
        },
        notes: ["Only the HotelAvailRQ element, as JSON: @name keys are attributes.", "100 hotels per search is best; at most 500."],
      },
      content: {
        single: true,
        build: (s) => ({ HotelContentRQ: { HotelContentList: { Hotel: { "@Code": first(s.ids) } } } }),
      },
    },
  },
  {
    slug: "dotw",
    name: "DOTW (WebBeds)",
    codes: master("dotw"),
    operations: {
      availability: {
        stay: true,
        build: (s) => ({
          request: {
            bookingDetails: {
              fromDate: s.checkIn,
              toDate: s.checkOut,
              currency: 520,
              rooms: {
                "@no": String(s.rooms),
                room: oneOrList(
                  each(s.rooms, (i) => ({
                    "@runno": String(i),
                    adultsCode: s.adults,
                    children: { "@no": "0" },
                    rateBasis: -1,
                    passengerNationality: 19,
                    passengerCountryOfResidence: 19,
                  })),
                ),
              },
            },
            return: {
              filters: {
                "@xmlns:a": "http://us.dotwconnect.com/xsd/atomicCondition",
                "@xmlns:c": "http://us.dotwconnect.com/xsd/complexCondition",
                "c:condition": {
                  "#sequence": [
                    { "a:condition": { fieldName: "hotelId", fieldTest: "in", fieldValues: { fieldValue: s.ids } } },
                    { operator: "AND" },
                    { "a:condition": { fieldName: "roomOnRequest", fieldTest: "equals", fieldValues: { fieldValue: 0 } } },
                  ],
                },
              },
            },
          },
        }),
        notes: [
          "At most 50 hotel ids per search; an id DOTW does not know answers no hotel, not an error.",
          "The supplier's Capabilities must have availability and content switched on.",
        ],
      },
      content: {
        single: true,
        stay: true,
        build: (s) => ({
          language: "en",
          request: {
            bookingDetails: {
              fromDate: s.checkIn,
              toDate: s.checkOut,
              currency: 520,
              rooms: { "@no": "1", room: { "@runno": "0", adultsCode: 1, children: { "@no": "0" }, rateBasis: -1 } },
            },
            return: {
              getRooms: true,
              filters: {
                "@xmlns:a": "http://us.dotwconnect.com/xsd/atomicCondition",
                "@xmlns:c": "http://us.dotwconnect.com/xsd/complexCondition",
                noPrice: true,
                "c:condition": {
                  "a:condition": { fieldName: "hotelId", fieldTest: "equals", fieldValues: { fieldValue: first(s.ids) } },
                },
              },
              fields: { field: ["hotelName", "fullAddress", "description1", "images"], roomField: ["name", "roomInfo"] },
            },
          },
        }),
        notes: ["fromDate must be today or later."],
      },
    },
  },
  {
    slug: "didahotel",
    name: "DidaTravel",
    codes: master("didahotel"),
    operations: {
      availability: {
        stay: true,
        build: (s) => ({
          HotelIDList: s.ids,
          CheckInDate: s.checkIn,
          CheckOutDate: s.checkOut,
          IsRealTime: { Value: true, RoomCount: s.rooms },
          RealTimeOccupancy: { AdultCount: s.adults, ChildCount: 0, ChildAgeDetails: [] },
          Currency: "USD",
          Nationality: "SA",
        }),
        notes: ["At most 50 hotel ids per search."],
      },
      content: {
        build: (s) => ({ hotelIds: s.ids.map(num) }),
      },
    },
  },
  {
    slug: "elonghotel",
    name: "eLong",
    codes: master("elonghotel"),
    operations: {
      availability: {
        single: true,
        stay: true,
        build: (s) => ({
          Request: {
            ArrivalDate: s.checkIn,
            DepartureDate: s.checkOut,
            HotelIds: first(s.ids),
            NumberOfAdults: s.adults,
            NumberOfRooms: s.rooms,
            PaymentType: "All",
            Options: "2",
          },
        }),
        notes: [
          "Dates are yyyy-MM-dd.",
          "One hotel per call outside mainland China (up to 10, comma separated, in mainland China).",
          'Options "2" adds the room names; "2,12" also each rate plan\'s cancellation rules.',
          "Version 1.62 and Local en_US are added when not sent.",
        ],
      },
      content: {
        single: true,
        build: (s) => ({ Request: { HotelId: first(s.ids) } }),
        notes: ['OBLIX asks for every part (Options "1,2,3,4,5,6") when Options is not sent.'],
      },
    },
  },
  {
    slug: "oryxhotel",
    name: "Oryx (TassPro)",
    codes: master("oryxhotel"),
    operations: {
      availability: {
        single: true,
        stay: true,
        build: (s) => ({
          SearchParameter: {
            HotelCode: first(s.ids),
            Nationality: "AE",
            Currency: "USD",
            CheckInDate: s.checkIn,
            CheckOutDate: s.checkOut,
            Rooms: { Room: each(s.rooms, (i) => ({ RoomIdentifier: i + 1, Adult: s.adults })) },
          },
        }),
        notes: [
          "One hotel per call: OBLIX searches, then asks RoomDetails for the hotel found and answers its rooms (two TassPro calls).",
          "DestinationCode is not needed with a HotelCode; a destination the hotel is not in hides it.",
          "No hotel found: the answer is the search's (hotels.hotel empty).",
        ],
      },
      content: {
        single: true,
        build: (s) => ({ hotelCode: first(s.ids) }),
      },
    },
  },
  {
    slug: "hyperguestdirect",
    name: "HyperGuest (direct)",
    codes: master("hyperguestdirect"),
    operations: {
      availability: {
        stay: true,
        build: (s) => ({
          checkIn: s.checkIn,
          nights: s.nights,
          guests: each(s.rooms, () => String(s.adults)).join("."),
          customerNationality: "IQ",
          hotelIds: s.ids.join(","),
        }),
        notes: [
          'guests: rooms separated by ".", each the adults then "-" and the children\'s ages separated by ",": "2-5,8.1".',
          "At most 250 hotels per call; each hotel answers in its own currency.",
        ],
      },
      content: {
        single: true,
        build: (s) => ({ hotelId: first(s.ids) }),
      },
    },
  },
];

const BY_SLUG = new Map(SUPPLIERS.map((s) => [s.slug, s]));

export function supplierTemplate(slug: string): SupplierTemplate | undefined {
  return BY_SLUG.get(slug);
}
