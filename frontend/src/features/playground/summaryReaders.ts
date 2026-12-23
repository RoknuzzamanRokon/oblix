/**
 * Readers that pick the priced offers out of a supplier's availability answer, for the
 * Playground's Summary. OBLIX returns every supplier's answer as it is, so each supplier
 * has its own reader. The rules (which board is Room only or Bed & breakfast, which price
 * field and which status count) are the ones cache-rate-supplier uses in
 * rateUpdate/<supplier>_rate.py, so both tools give the same minimums.
 *
 * XML suppliers come in xmltodict's shape (backend/app/supplier_adapters/base/xml_body.py):
 * "@name" attributes, "#text", and one element as an object where several are a list.
 */

export type Kind = "RO" | "BB";

/** One priced choice in the answer: a room (or a room combination) with its board. */
export type Offer = {
  hotel: string;
  room: string | null;
  /** The supplier's own board code or name. */
  board: string;
  /** Room only or Bed & breakfast by the supplier's rule; null for any other board. */
  kind: Kind | null;
  /** What the supplier gives for the whole stay (all nights, all rooms). */
  price: number;
  currency: string | null;
  /** False when the offer is on request or not available: counted, but not priced. */
  bookable: boolean;
};

/** The lowest price of one board of a hotel, for a supplier that has no board on each offer. */
export type BoardMinimum = { hotel: string; board: string; kind: Kind | null; price: number; currency: string | null };

export type Reading = {
  /** Hotels in the answer, with or without offers. */
  hotels: string[];
  offers: Offer[];
  /** Set when the boards come only as each board's lowest price (eBookingCenter). */
  boardMinimums?: BoardMinimum[];
};

export type SupplierReader = {
  /** How this reader decides the board and the price, shown under the summary. */
  rule: string;
  notes?: string[];
  /** null when the answer is not in the shape this reader knows. */
  read: (data: unknown, request: unknown) => Reading | null;
};

type Obj = Record<string, unknown>;

const isObj = (value: unknown): value is Obj => typeof value === "object" && value !== null && !Array.isArray(value);

/** A list as a list, one item as a list of one, nothing as an empty list. */
function list(value: unknown): unknown[] {
  if (Array.isArray(value)) return value;
  return value === undefined || value === null ? [] : [value];
}

const objs = (value: unknown): Obj[] => list(value).filter(isObj);

function at(value: unknown, ...keys: string[]): unknown {
  let current = value;
  for (const key of keys) current = isObj(current) ? current[key] : undefined;
  return current;
}

/** Text of a string, a number, or an XML element with "#text"; null when empty. */
function text(value: unknown): string | null {
  if (typeof value === "string") return value.trim() || null;
  if (typeof value === "number" && Number.isFinite(value)) return String(value);
  if (isObj(value)) return text(value["#text"]);
  return null;
}

/** A price above zero, else null (missing, not a number, zero or less). */
function amount(value: unknown): number | null {
  const t = text(value);
  if (t === null) return null;
  const n = Number(t);
  return Number.isFinite(n) && n > 0 ? n : null;
}

/** Every object under `key` anywhere below `value` (ElementTree's iter()). */
function collect(value: unknown, key: string, out: Obj[] = []): Obj[] {
  if (Array.isArray(value)) {
    for (const item of value) collect(item, key, out);
  } else if (isObj(value)) {
    for (const [name, child] of Object.entries(value)) {
      if (name === key) out.push(...objs(child));
      else collect(child, key, out);
    }
  }
  return out;
}

const has = (data: unknown, ...keys: string[]): data is Obj => isObj(data) && keys.some((key) => key in data);

function kindOf(value: string | null, roomOnly: string[], breakfast: string[]): Kind | null {
  if (value === null) return null;
  if (roomOnly.includes(value)) return "RO";
  return breakfast.includes(value) ? "BB" : null;
}

const joined = (values: unknown[], separator = ", "): string | null =>
  values
    .map(text)
    .filter((v): v is string => v !== null)
    .join(separator) || null;

class Answer {
  private readonly ids = new Set<string>();
  readonly offers: Offer[] = [];
  readonly minimums: BoardMinimum[] = [];

  hotel(value: unknown): string | null {
    const id = text(value);
    if (id !== null) this.ids.add(id);
    return id;
  }

  offer(hotel: string, room: string | null, board: string | null, kind: Kind | null, price: number | null, currency: string | null, bookable = true) {
    if (price !== null) this.offers.push({ hotel, room, board: board ?? "unknown", kind, price, currency, bookable });
  }

  reading(withMinimums = false): Reading {
    return { hotels: [...this.ids], offers: this.offers, ...(withMinimums ? { boardMinimums: this.minimums } : {}) };
  }
}

const RESTEL_CURRENCIES: Record<string, string> = { DO: "USD", EU: "EUR" };
const DOTW_CURRENCIES: Record<string, string> = { "520": "USD", "492": "SAR" };
const DOTW_BOARDS: Record<string, string> = {
  "0": "Room only",
  "1331": "Breakfast",
  "1334": "Half board",
  "1335": "Full board",
  "1336": "All inclusive",
};
const PAXIMUM_RO_NAMES = ["room only", "ro", "no meal", "no meals"];
const PAXIMUM_BB_NAMES = ["bed & breakfast", "bed and breakfast", "bb", "breakfast"];

/** eLong's board of one rate plan from meals.dayMealTable (the plan's name and BreakfastCount do not tell it). */
function elongBoard(plan: Obj): [string | null, Kind | null] {
  const days = objs(at(plan, "meals", "dayMealTable"));
  if (days.length === 0) return [null, null];
  const total = (key: string) => days.reduce((sum, day) => sum + (Number(text(day[key])) || 0), 0);
  if (total("lunchShare") > 0 || total("dinnerShare") > 0) return ["Lunch or dinner", null];
  return total("breakfastShare") > 0 ? ["Breakfast", "BB"] : ["No meals", "RO"];
}

/** Paximum's board of one room: by its board group, else (no group or Uncategorized) by its board name. */
function paximumBoard(room: Obj): Kind | null {
  const groups = new Set(objs(room.boardGroups).map((g) => (typeof g.name === "string" ? g.name.trim().toLowerCase() : "")));
  if (groups.has("room only")) return "RO";
  if (groups.has("bed and breakfast")) return "BB";
  if ([...groups].some((g) => g !== "uncategorized")) return null;
  const name = (text(room.boardName) ?? "").toLowerCase();
  return kindOf(name, PAXIMUM_RO_NAMES, PAXIMUM_BB_NAMES);
}

export const READERS: Record<string, SupplierReader> = {
  hotelbeds: {
    rule: "Room only = boardCode RO, Bed & breakfast = boardCode BB. Price = rates[].net (net price of the stay), currency = the hotel's currency.",
    read(data) {
      if (!has(data, "hotels")) return null;
      const out = new Answer();
      for (const h of objs(at(data, "hotels", "hotels"))) {
        const id = out.hotel(h.code);
        if (id === null) continue;
        const currency = text(h.currency);
        for (const room of objs(h.rooms)) {
          for (const rate of objs(room.rates)) {
            const board = text(rate.boardCode);
            out.offer(id, text(room.name), board, kindOf(board, ["RO"], ["BB"]), amount(rate.net), currency);
          }
        }
      }
      return out.reading();
    },
  },

  agoda: {
    rule: "Room only = freeBreakfast false, Bed & breakfast = freeBreakfast true. Price = rooms[].totalPayment.inclusive (the stay with taxes).",
    notes: ["With more than 30 propertyIds Agoda answers only the cheapest room of each hotel."],
    read(data) {
      if (!has(data, "properties", "errorMessage")) return null;
      const out = new Answer();
      for (const p of objs(data.properties)) {
        const id = out.hotel(p.propertyId);
        if (id === null) continue;
        for (const room of objs(p.rooms)) {
          const breakfast = room.freeBreakfast;
          const kind = breakfast === true ? "BB" : breakfast === false ? "RO" : null;
          const board = breakfast === true ? "Free breakfast" : breakfast === false ? "No breakfast" : null;
          out.offer(id, text(room.roomName), board, kind, amount(at(room, "totalPayment", "inclusive")), text(at(room, "rate", "currency")));
        }
      }
      return out.reading();
    },
  },

  ratehawkhotel: {
    rule: 'Room only = meal "nomeal", Bed & breakfast = meal "breakfast". Price = the lowest payment_types[].show_amount in the asked currency.',
    read(data, request) {
      if (!has(data, "data", "status", "error")) return null;
      const out = new Answer();
      const asked = text(at(request, "currency"));
      for (const h of objs(at(data, "data", "hotels"))) {
        const id = out.hotel(h.id ?? h.hid);
        if (id === null) continue;
        for (const rate of objs(h.rates)) {
          const types = objs(at(rate, "payment_options", "payment_types"));
          const inAsked = asked ? types.filter((t) => text(t.show_currency_code) === asked) : [];
          let price: number | null = null;
          let currency: string | null = null;
          for (const t of inAsked.length ? inAsked : types) {
            const value = amount(t.show_amount);
            if (value !== null && (price === null || value < price)) {
              price = value;
              currency = text(t.show_currency_code);
            }
          }
          const meal = text(rate.meal);
          out.offer(id, text(rate.room_name), meal, kindOf(meal, ["nomeal"], ["breakfast"]), price, currency);
        }
      }
      return out.reading();
    },
  },

  tourmindhotel: {
    rule: "Room only = MealInfo.MealType 1, Bed & breakfast = MealType 2. Price = RateInfos[].TotalPrice.",
    notes: ["Tourmind's first answer often misses rates that come later: ask again a few minutes later for the lowest price."],
    read(data) {
      if (!has(data, "Hotels")) return null;
      const out = new Answer();
      for (const h of objs(data.Hotels)) {
        const id = out.hotel(h.HotelCode);
        if (id === null) continue;
        for (const roomType of objs(h.RoomTypes)) {
          for (const rate of objs(roomType.RateInfos)) {
            const meal = text(at(rate, "MealInfo", "MealType"));
            out.offer(
              id,
              text(rate.Name) ?? text(roomType.Name),
              meal === null ? null : `MealType ${meal}`,
              kindOf(meal, ["1"], ["2"]),
              amount(rate.TotalPrice),
              text(rate.CurrencyCode),
            );
          }
        }
      }
      return out.reading();
    },
  },

  ebookinghotel: {
    rule: "Boards from hotels[].boardBasis[]: code RO = Room only, BB = Bed & breakfast, with each board's lowest price. Offers = the packages in hotels[].offers[].",
    notes: ["eBookingCenter gives only the lowest price of each board, not a board on every offer: Max is not known."],
    read(data) {
      if (!has(data, "hotels")) return null;
      const out = new Answer();
      for (const h of objs(data.hotels)) {
        const id = out.hotel(h.index);
        if (id === null) continue;
        const hotelCurrency = text(at(h, "minPrice", "currency"));
        for (const offer of objs(h.offers)) {
          const names = new Map(objs(offer.rooms).map((r) => [text(r.index), text(r.name)]));
          for (const pkg of objs(offer.packages)) {
            const selling = at(pkg, "price", "selling");
            const code = objs(pkg.packageRooms)
              .flatMap((pr) => objs(pr.roomReferences))
              .filter((ref) => ref.selected !== false)
              .map((ref) => text(ref.roomCode))[0];
            out.offer(id, code ? (names.get(code) ?? null) : null, null, null, amount(at(selling, "value")), text(at(selling, "currency")) ?? hotelCurrency);
          }
        }
        for (const board of objs(h.boardBasis)) {
          const price = amount(at(board, "price", "value"));
          const code = text(board.code);
          if (price === null || code === null) continue;
          out.minimums.push({ hotel: id, board: code, kind: kindOf(code, ["RO"], ["BB"]), price, currency: text(at(board, "price", "currency")) ?? hotelCurrency });
        }
      }
      return out.reading(true);
    },
  },

  goglobal: {
    rule: "Room only = Offers[].RoomBasis RO, Bed & breakfast = RoomBasis BB. Price = Offers[].TotalPrice.",
    read(data) {
      if (!has(data, "Hotels", "Header")) return null;
      const out = new Answer();
      for (const h of objs(data.Hotels)) {
        const id = out.hotel(h.HotelCode);
        if (id === null) continue;
        for (const offer of objs(h.Offers)) {
          const basis = text(offer.RoomBasis);
          out.offer(id, joined(list(offer.Rooms)), basis, kindOf(basis, ["RO"], ["BB"]), amount(offer.TotalPrice), text(offer.Currency));
        }
      }
      return out.reading();
    },
  },

  ean: {
    rule: 'Bed & breakfast = a rate with "breakfast" in an amenity name, Room only = every other rate. Price = occupancy_pricing totals.inclusive in the request currency, summed over the asked rooms. Only status "available" counts.',
    notes: ["Rapid has no board code, so half board and the like count as Room only here."],
    read(data, request) {
      if (!Array.isArray(data)) return null;
      const out = new Answer();
      const occupancies = list(at(request, "occupancy"))
        .map(text)
        .filter((o): o is string => o !== null);
      for (const p of objs(data)) {
        const id = out.hotel(p.property_id);
        if (id === null) continue;
        for (const room of objs(p.rooms)) {
          for (const rate of objs(room.rates)) {
            const pricing = isObj(rate.occupancy_pricing) ? rate.occupancy_pricing : {};
            const keys = occupancies.length ? occupancies : Object.keys(pricing);
            const totals = keys.map((k) => at(pricing[k], "totals", "inclusive", "request_currency"));
            const values = totals.map((t) => amount(at(t, "value")));
            const price = values.length && values.every((v) => v !== null) ? values.reduce<number>((sum, v) => sum + (v ?? 0), 0) : null;
            const breakfast = Object.values(isObj(rate.amenities) ? rate.amenities : {}).some((a) =>
              (text(at(a, "name")) ?? "").toLowerCase().includes("breakfast"),
            );
            out.offer(
              id,
              text(room.room_name) ?? text(room.id),
              breakfast ? "Breakfast amenity" : "No breakfast amenity",
              breakfast ? "BB" : "RO",
              price,
              text(at(totals[0], "currency")),
              text(rate.status) === "available",
            );
          }
        }
      }
      return out.reading();
    },
  },

  restel: {
    rule: 'Room only = reg cod RO or OB (only bed), Bed & breakfast = reg cod BB. Price = reg prr (the stay); currency DO = USD, EU = EUR. Only esr "OK" counts (RQ = on request).',
    read(data) {
      if (!has(data, "respuesta")) return null;
      const out = new Answer();
      for (const h of objs(at(data, "respuesta", "param", "hotls", "hot"))) {
        const id = out.hotel(h.cod);
        if (id === null) continue;
        const rooms = objs(h.res)
          .flatMap((res) => objs(res.pax))
          .flatMap((pax) => objs(pax.hab));
        for (const room of rooms) {
          for (const rate of objs(room.reg)) {
            const board = text(rate["@cod"]);
            const division = text(rate["@div"]);
            out.offer(
              id,
              text(room["@desc"]) ?? text(room["@cod"]),
              board,
              kindOf(board, ["RO", "OB"], ["BB"]),
              amount(rate["@prr"]),
              division === null ? null : (RESTEL_CURRENCIES[division] ?? division),
              text(rate["@esr"]) === "OK",
            );
          }
        }
      }
      return out.reading();
    },
  },

  mgholiday: {
    rule: "Room only = roomDetails[].mealPlan RO, Bed & breakfast = mealPlan BDBF. Price = roomDetails[].netPrice; currency = the answer's currency. availFlag false is not bookable.",
    read(data) {
      if (!has(data, "hotels", "status")) return null;
      const out = new Answer();
      const currency = text(data.currency);
      for (const h of objs(at(data, "hotels", "hotel"))) {
        const id = out.hotel(h.code);
        if (id === null) continue;
        for (const room of objs(h.roomDetails)) {
          const meal = text(room.mealPlan);
          out.offer(id, text(room.name), meal, kindOf(meal, ["RO"], ["BDBF"]), amount(room.netPrice), currency, room.availFlag !== false);
        }
      }
      return out.reading();
    },
  },

  tbohotel: {
    rule: "Room only = Rooms[].MealType Room_Only, Bed & breakfast = MealType BreakFast. Price = Rooms[].TotalFare; currency = the hotel's Currency.",
    read(data) {
      if (!has(data, "HotelResult", "Status")) return null;
      const out = new Answer();
      for (const h of objs(data.HotelResult)) {
        const id = out.hotel(h.HotelCode);
        if (id === null) continue;
        const currency = text(h.Currency);
        for (const room of objs(h.Rooms)) {
          const meal = text(room.MealType);
          out.offer(id, joined(list(room.Name)), meal, kindOf(meal?.toLowerCase() ?? null, ["room_only"], ["breakfast"]), amount(room.TotalFare), currency);
        }
      }
      return out.reading();
    },
  },

  "stuba-tgx": {
    rule: 'Room only = options[].boardCode 1000041, Bed & breakfast = boardCode 1. Price = options[].price.net. Only status "OK" counts.',
    read(data) {
      const search = at(data, "data", "hotelX", "search");
      if (!isObj(search)) return null;
      const out = new Answer();
      for (const option of objs(search.options)) {
        const id = out.hotel(option.hotelCode);
        if (id === null) continue;
        const board = text(option.boardCode);
        out.offer(
          id,
          joined(objs(option.rooms).map((r) => r.description)),
          board,
          kindOf(board, ["1000041"], ["1"]),
          amount(at(option, "price", "net")),
          text(at(option, "price", "currency")),
          text(option.status) === "OK",
        );
      }
      return out.reading();
    },
  },

  paximumhotel: {
    rule: 'Board group "Room Only" = Room only, "Bed and Breakfast" = Bed & breakfast; without a group (or Uncategorized) the board name decides. Price = offers[].price.amount. isAvailable false is not bookable.',
    read(data) {
      if (!has(data, "body", "header")) return null;
      const out = new Answer();
      for (const h of objs(at(data, "body", "hotels"))) {
        const id = out.hotel(h.id);
        if (id === null) continue;
        for (const offer of objs(h.offers)) {
          const rooms = objs(offer.rooms);
          const kinds = new Set(rooms.map(paximumBoard));
          const kind = kinds.size === 1 ? [...kinds][0] : null;
          const boards = [...new Set(rooms.map((r) => text(r.boardName)).filter((b): b is string => b !== null))];
          out.offer(
            id,
            joined(rooms.map((r) => r.roomName)),
            boards.join(" + ") || null,
            kind,
            amount(at(offer, "price", "amount")),
            text(at(offer, "price", "currency")),
            Boolean(offer.isAvailable),
          );
        }
      }
      return out.reading();
    },
  },

  travelrobothotel: {
    rule: "Room only = RoomAlternatives[].BoardCode RO, Bed & breakfast = BoardCode BB. Price = RoomAlternatives[].TotalAmount (base + tax).",
    read(data) {
      if (!has(data, "Result", "HasError")) return null;
      const out = new Answer();
      for (const h of objs(at(data, "Result", "Hotels"))) {
        const id = out.hotel(at(h, "Hotel", "HotelCode"));
        if (id === null) continue;
        for (const room of objs(h.Rooms)) {
          for (const alt of objs(room.RoomAlternatives)) {
            const board = text(alt.BoardCode)?.toUpperCase() ?? null;
            out.offer(id, text(alt.RoomName), board, kindOf(board, ["RO"], ["BB"]), amount(alt.TotalAmount), text(alt.CurrencyCode));
          }
        }
      }
      return out.reading();
    },
  },

  roiboshotel: {
    rule: 'Room only = Board Type SA, Bed & breakfast = Board Type AD. Price = Prices/Price/TotalFixAmounts Nett. Only Status "OK" counts (RQ = on request).',
    read(data) {
      const rs = at(data, "AvailabilityRS");
      if (!isObj(rs)) return null;
      const out = new Answer();
      for (const h of objs(at(rs, "Results", "HotelResult"))) {
        const id = out.hotel(h["@Code"] ?? h["@JPCode"]);
        if (id === null) continue;
        for (const option of collect(h, "HotelOption")) {
          const price = objs(at(option, "Prices", "Price"))[0];
          const boardNode = option.Board;
          const type = isObj(boardNode) ? (text(boardNode["@Type"])?.toUpperCase() ?? null) : null;
          const names = [...new Set(objs(at(option, "HotelRooms", "HotelRoom")).map((r) => text(r.Name)))];
          out.offer(
            id,
            joined(names, " + "),
            type ?? text(boardNode),
            kindOf(type, ["SA"], ["AD"]),
            amount(at(price, "TotalFixAmounts", "@Nett")),
            text(at(price, "@Currency")),
            text(option["@Status"]) === "OK",
          );
        }
      }
      return out.reading();
    },
  },

  dotw: {
    rule: "Room only = rateBasis id 0, Bed & breakfast = rateBasis id 1331. Price = rateBasis total (net price of the stay); currency = the asked currency (520 = USD).",
    notes: ["With rateBasis -1 DOTW answers, per room type, only the cheapest rate of each meal type."],
    read(data, request) {
      const result = at(data, "result");
      if (!isObj(result)) return null;
      const out = new Answer();
      const code = text(at(request, "request", "bookingDetails", "currency"));
      const currency = text(result.currencyShort) ?? (code === null ? null : (DOTW_CURRENCIES[code] ?? `DOTW currency ${code}`));
      for (const h of objs(at(result, "hotels", "hotel"))) {
        const id = out.hotel(h["@hotelid"]);
        if (id === null) continue;
        for (const roomType of collect(h, "roomType")) {
          for (const rate of collect(roomType, "rateBasis")) {
            const basis = text(rate["@id"]);
            const board = basis === null ? null : (DOTW_BOARDS[basis] ?? `rateBasis ${basis}`);
            out.offer(id, text(roomType.name), board, kindOf(basis, ["0"], ["1331"]), amount(rate.total), currency);
          }
        }
      }
      return out.reading();
    },
  },

  didahotel: {
    rule: "Room only = MealType 1 on every night of PriceList, Bed & breakfast = MealType 2 on every night. Price = RatePlanList[].TotalPrice (the stay). Only RoomStatus 1 counts.",
    read(data) {
      if (!has(data, "Success", "Error")) return null;
      const out = new Answer();
      for (const h of objs(at(data, "Success", "PriceDetails", "HotelList"))) {
        const id = out.hotel(h.HotelID);
        if (id === null) continue;
        for (const plan of objs(h.RatePlanList)) {
          const meals = new Set(objs(plan.PriceList).map((night) => text(night.MealType)));
          const meal = meals.size === 1 ? [...meals][0] : null;
          out.offer(
            id,
            text(plan.RoomName) ?? text(plan.RatePlanName),
            meal !== null ? `MealType ${meal}` : meals.size > 1 ? "Mixed meals" : null,
            kindOf(meal, ["1"], ["2"]),
            amount(plan.TotalPrice),
            text(plan.Currency),
            text(plan.RoomStatus) === "1",
          );
        }
      }
      return out.reading();
    },
  },

  elonghotel: {
    rule: "Room only = no breakfast, lunch or dinner in meals.dayMealTable, Bed & breakfast = breakfast and no lunch or dinner. Price = RatePlans[].TotalRate (eLong's selling price, Member). Only Status true, on the plan and every night, counts.",
    notes: ["RatePlanName and BreakfastCount do not tell the board (live test 2026-12-07: every plan was named \"no breakfast\")."],
    read(data) {
      if (!has(data, "Code", "Result")) return null;
      const out = new Answer();
      for (const h of objs(at(data, "Result", "Hotels"))) {
        const id = out.hotel(h.HotelId);
        if (id === null) continue;
        for (const room of objs(h.Rooms)) {
          for (const plan of objs(room.RatePlans)) {
            const [board, kind] = elongBoard(plan);
            const sellable = plan.Status === true && objs(plan.NightlyRates).every((night) => night.Status === true);
            out.offer(id, text(room.NameEn) ?? text(room.Name), board, kind, amount(plan.TotalRate), text(plan.CurrencyCode), sellable);
          }
        }
      }
      return out.reading();
    },
  },

  oryxhotel: {
    rule: "Room only = mealCode RO, Bed & breakfast = mealCode BB (the meal name when mealCode is empty). Price = rooms.room[].price.net (gross + tax, per room for the stay), currency = monetary.currency.code. Only status Available counts.",
    notes: [
      "The answer is RoomDetails' when the hotel was found, else the search's (no rooms).",
      "With more than one room, each offer is one room (roomIdentifier), not the whole booking.",
    ],
    read(data) {
      if (!has(data, "hotel", "hotels", "errorInfo")) return null;
      const out = new Answer();
      const currency = text(at(data, "monetary", "currency", "code"));
      const hotels = isObj(data.hotel) ? [data.hotel] : objs(at(data, "hotels", "hotel"));
      for (const h of hotels) {
        const id = out.hotel(h.code);
        if (id === null) continue;
        for (const room of objs(at(h, "rooms", "room"))) {
          const code = text(room.mealCode);
          const meal = text(room.meal);
          const kind = code !== null ? kindOf(code, ["RO"], ["BB"]) : kindOf(meal, ["Room Only"], ["Bed and Breakfast"]);
          out.offer(id, text(room.roomName), code ?? meal, kind, amount(at(room, "price", "net")), currency, text(room.status) === "Available");
        }
      }
      return out.reading();
    },
  },
  hyperguestdirect: {
    rule: "Room only = board RO, Bed & breakfast = board BB. Price = ratePlans[].prices.net.price (the room for the whole stay), currency = prices.net.currency. A rate plan counts when it is immediate (isImmediate) and the room type has rooms left.",
    notes: [
      "Each hotel answers in its own currency.",
      "With more than one room, each offer is one room (searchedPax), not the whole booking.",
    ],
    read(data) {
      if (!has(data, "results")) return null;
      const out = new Answer();
      for (const h of objs(data.results)) {
        const id = out.hotel(h.propertyId);
        if (id === null) continue;
        for (const room of objs(h.rooms)) {
          const left = room.numberOfAvailableRooms;
          const available = typeof left !== "number" || left > 0;
          for (const plan of objs(room.ratePlans)) {
            const board = text(plan.board);
            const net = at(plan, "prices", "net");
            out.offer(id, text(room.roomName), board, kindOf(board, ["RO"], ["BB"]), amount(at(net, "price")), text(at(net, "currency")), available && plan.isImmediate !== false);
          }
        }
      }
      return out.reading();
    },
  },
};
