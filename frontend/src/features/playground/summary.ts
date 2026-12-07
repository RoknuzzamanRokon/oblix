/**
 * The Playground's Summary of an availability answer: how many hotels, offers and room
 * types came back, which boards, and the lowest and highest Room only and Bed & breakfast
 * prices, per currency and per hotel. summaryReaders.ts reads each supplier's answer.
 */

import { readerOf, type Kind, type Reading } from "@/features/playground/summaryReaders";

export type { Kind } from "@/features/playground/summaryReaders";

export const KINDS: Kind[] = ["RO", "BB"];
export const KIND_LABEL: Record<Kind, string> = { RO: "Room only", BB: "Bed & breakfast" };

/** What the Playground knew when it sent the request. */
export type SummaryContext = {
  supplier: string;
  operation: string;
  /** The body that was sent. */
  request: Record<string, unknown>;
  /** The hotel ids of the form; null when the body was edited by hand. */
  asked: string[] | null;
  /** Nights of the stay; null when not known. */
  nights: number | null;
};

/** max is null when only minimums are known. */
export type Range = { min: number; max: number | null; count: number };

export type PriceRow = { currency: string | null } & Record<Kind, Range | null>;

export type HotelRow = {
  hotel: string;
  currency: string | null;
  offers: number;
  onRequest: number;
  roomTypes: number;
} & Record<Kind, Range | null>;

export type BoardCount = { label: string; kind: Kind | null; count: number };

export type Summary = {
  /** Hotel ids asked; null when not known. */
  asked: number | null;
  withRates: number;
  offers: number;
  onRequest: number;
  roomTypes: number;
  currencies: (string | null)[];
  boards: BoardCount[];
  prices: PriceRow[];
  hotels: HotelRow[];
  /** Hotels asked (or answered) without any offer. */
  noRates: string[];
  /** The boards are only each board's lowest price per hotel (counts are hotels, Max is not known). */
  minimumsOnly: boolean;
};

export type SummaryResult =
  | { state: "ok"; summary: Summary; rule: string; notes: string[] }
  | { state: "unreadable"; rule: string; notes: string[] };

export function hasSummary(supplier: string, operation: string): boolean {
  return operation === "availability" && readerOf(supplier) !== undefined;
}

function widen(range: Range | null, price: number, maxKnown: boolean): Range {
  if (!range) return { min: price, max: maxKnown ? price : null, count: 1 };
  return {
    min: Math.min(range.min, price),
    max: maxKnown && range.max !== null ? Math.max(range.max, price) : null,
    count: range.count + 1,
  };
}

const labelOf = (board: string, kind: Kind | null): string => (kind ? KIND_LABEL[kind] : board);

function boardOrder(a: BoardCount, b: BoardCount): number {
  const rank = (x: BoardCount) => (x.kind === "RO" ? 0 : x.kind === "BB" ? 1 : 2);
  return rank(a) - rank(b) || b.count - a.count || a.label.localeCompare(b.label);
}

export function summarize(reading: Reading, asked: string[] | null): Summary {
  const minimums = reading.boardMinimums;
  const minimumsOnly = minimums !== undefined;
  const bookable = reading.offers.filter((o) => o.bookable);

  const currencies = [...new Set([...bookable.map((o) => o.currency), ...(minimums ?? []).map((m) => m.currency)])];

  const boardMap = new Map<string, BoardCount & { hotels: Set<string> }>();
  const countBoard = (board: string, kind: Kind | null, hotel: string) => {
    const label = labelOf(board, kind);
    const entry = boardMap.get(label) ?? { label, kind, count: 0, hotels: new Set<string>() };
    entry.count += 1;
    entry.hotels.add(hotel);
    boardMap.set(label, entry);
  };
  if (minimums) for (const m of minimums) countBoard(m.board, m.kind, m.hotel);
  else for (const o of bookable) countBoard(o.board, o.kind, o.hotel);
  const boards = [...boardMap.values()]
    .map(({ label, kind, count, hotels }) => ({ label, kind, count: minimumsOnly ? hotels.size : count }))
    .sort(boardOrder);

  const priceMap = new Map<string | null, PriceRow>();
  const priced = minimums ?? bookable;
  for (const p of priced) {
    if (!p.kind) continue;
    const row = priceMap.get(p.currency) ?? { currency: p.currency, RO: null, BB: null };
    row[p.kind] = widen(row[p.kind], p.price, !minimumsOnly);
    priceMap.set(p.currency, row);
  }
  const prices = priceMap.size ? [...priceMap.values()] : [{ currency: currencies[0] ?? null, RO: null, BB: null }];

  const rows = new Map<string, HotelRow & { rooms: Set<string> }>();
  const rowOf = (hotel: string, currency: string | null) => {
    const key = `${hotel}\u0000${currency ?? ""}`;
    let row = rows.get(key);
    if (!row) {
      row = { hotel, currency, offers: 0, onRequest: 0, roomTypes: 0, RO: null, BB: null, rooms: new Set<string>() };
      rows.set(key, row);
    }
    return row;
  };
  for (const o of reading.offers) {
    const row = rowOf(o.hotel, o.currency);
    if (!o.bookable) {
      row.onRequest += 1;
      continue;
    }
    row.offers += 1;
    if (o.room) row.rooms.add(o.room);
    if (o.kind && !minimumsOnly) row[o.kind] = widen(row[o.kind], o.price, true);
  }
  for (const m of minimums ?? []) {
    if (m.kind) {
      const row = rowOf(m.hotel, m.currency);
      row[m.kind] = widen(row[m.kind], m.price, false);
    }
  }

  const order = [...new Set([...(asked ?? []).map((id) => id.trim()), ...reading.hotels, ...reading.offers.map((o) => o.hotel)])];
  const position = new Map(order.map((id, i) => [id, i]));
  const hotels = [...rows.values()]
    .map(({ rooms, ...row }) => ({ ...row, roomTypes: rooms.size }))
    .sort((a, b) => (position.get(a.hotel) ?? 0) - (position.get(b.hotel) ?? 0));
  const withRates = new Set(hotels.filter((h) => h.offers > 0 || h.RO || h.BB).map((h) => h.hotel));
  const listed = new Set(hotels.map((h) => h.hotel));
  const roomTypes = new Set(bookable.filter((o) => o.room).map((o) => `${o.hotel}\u0000${o.room}`));

  return {
    asked: asked ? new Set(asked.map((id) => id.trim())).size : null,
    withRates: withRates.size,
    offers: bookable.length,
    onRequest: reading.offers.length - bookable.length,
    roomTypes: roomTypes.size,
    currencies,
    boards,
    prices,
    hotels,
    noRates: order.filter((id) => !listed.has(id)),
    minimumsOnly,
  };
}

/** null when there is no reader for this supplier (or the operation is not availability). */
export function summarizeAnswer(context: SummaryContext, data: unknown): SummaryResult | null {
  const reader = readerOf(context.supplier);
  if (reader === undefined || !hasSummary(context.supplier, context.operation)) return null;
  const about = { rule: reader.rule, notes: reader.notes ?? [] };
  let reading: Reading | null = null;
  try {
    reading = reader.read(data, context.request);
  } catch {
    reading = null;
  }
  return reading ? { state: "ok", summary: summarize(reading, context.asked), ...about } : { state: "unreadable", ...about };
}
