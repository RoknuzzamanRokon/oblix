import type { ReactNode } from "react";

import { Badge } from "@/components/StatusPill";
import { Table, Td, Th, Tr } from "@/components/ui/Table";
import { KIND_LABEL, KINDS, type Range, type SummaryResult } from "@/features/playground/summary";

const money = (n: number) => n.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

const num = "text-right font-mono tabular";

function Stat({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex min-w-0 flex-col gap-1 rounded-lg border border-line-soft bg-sunken px-3 py-2.5">
      <span className="text-[11px] text-ink-subtle">{label}</span>
      <span className="truncate font-mono text-lg leading-tight text-ink tabular">{children}</span>
    </div>
  );
}

function Price({ range, part }: { range: Range | null; part: "min" | "max" }) {
  const value = range?.[part];
  if (value === null || value === undefined) {
    return <Td className={`${num} text-ink-faint`}>{range && part === "max" ? "not known" : "—"}</Td>;
  }
  return <Td className={num}>{money(value)}</Td>;
}

function HowRead({ rule, notes }: { rule: string; notes: string[] }) {
  return (
    <div className="flex flex-col gap-1 text-xs text-ink-subtle">
      <p>
        <span className="text-ink-muted">How this supplier is read:</span> {rule}
      </p>
      {notes.map((n) => (
        <p key={n}>{n}</p>
      ))}
    </div>
  );
}

export function SummaryView({ result, nights }: { result: SummaryResult; nights: number | null }) {
  if (result.state === "unreadable") {
    return (
      <div className="flex flex-col gap-3">
        <p className="rounded-lg border border-warn/25 bg-warn/10 px-3 py-2.5 text-[13px] text-warn">
          This answer is not in the shape the summary knows for this supplier. Data (JSON) shows it as it came.
        </p>
        <HowRead rule={result.rule} notes={result.notes} />
      </div>
    );
  }

  const s = result.summary;
  const count = s.minimumsOnly ? "Hotels" : "Offers";
  const onRequestColumn = s.hotels.some((h) => h.onRequest > 0);
  const hotelColumns = onRequestColumn ? 8 : 7;
  const stay = nights ? `${nights} night${nights === 1 ? "" : "s"}, all rooms` : "all nights, all rooms";

  return (
    <div className="flex flex-col gap-5">
      <div className="grid grid-cols-[repeat(auto-fit,minmax(130px,1fr))] gap-3">
        <Stat label="Hotels with rates">{s.asked !== null ? `${s.withRates} of ${s.asked}` : s.withRates}</Stat>
        <Stat label={s.minimumsOnly ? "Offers (packages)" : "Offers"}>{s.offers}</Stat>
        <Stat label="Room types">{s.roomTypes}</Stat>
        {s.onRequest ? <Stat label="On request / not available">{s.onRequest}</Stat> : null}
        <Stat label="Currency">{s.currencies.map((c) => c ?? "—").join(", ") || "—"}</Stat>
      </div>

      <div className="flex flex-col gap-1.5">
        <span className="text-xs text-ink-subtle">
          Boards ({s.minimumsOnly ? "hotels that have each" : "bookable offers of each"})
        </span>
        {s.boards.length ? (
          <div className="flex flex-wrap gap-1.5">
            {s.boards.map((b) => (
              <Badge key={b.label} tone={b.kind ? "accent" : "neutral"}>
                {b.label} <span className="font-mono tabular">{b.count}</span>
              </Badge>
            ))}
          </div>
        ) : (
          <span className="text-[13px] text-ink-subtle">No offers.</span>
        )}
      </div>

      <div className="flex flex-col gap-1.5">
        <Table
          framed
          head={
            <tr>
              <Th>Board</Th>
              <Th className="text-right">Min</Th>
              <Th className="text-right">Max</Th>
              <Th className="text-right">{count}</Th>
              <Th>Currency</Th>
            </tr>
          }
        >
          {s.prices.flatMap((p) =>
            KINDS.map((kind) => (
              <Tr key={`${p.currency ?? ""}-${kind}`}>
                <Td>{KIND_LABEL[kind]}</Td>
                {p[kind] ? (
                  <>
                    <Price range={p[kind]} part="min" />
                    <Price range={p[kind]} part="max" />
                    <Td className={num}>{p[kind]?.count}</Td>
                  </>
                ) : (
                  <Td colSpan={3} className="text-ink-subtle">
                    No offers
                  </Td>
                )}
                <Td className="font-mono">{p.currency ?? "—"}</Td>
              </Tr>
            )),
          )}
        </Table>
        <p className="text-xs text-ink-subtle">
          The supplier&apos;s price for the whole stay ({stay}). Offers on request or not available are left out.
        </p>
      </div>

      {s.hotels.length + s.noRates.length > 1 ? (
        <Table
          framed
          head={
            <tr>
              <Th>Hotel</Th>
              <Th className="text-right">Offers</Th>
              <Th className="text-right">Room types</Th>
              {onRequestColumn ? <Th className="text-right">On request</Th> : null}
              <Th className="text-right">RO min</Th>
              <Th className="text-right">RO max</Th>
              <Th className="text-right">BB min</Th>
              <Th className="text-right">BB max</Th>
              <Th>Currency</Th>
            </tr>
          }
        >
          {s.hotels.map((h) => (
            <Tr key={`${h.hotel}-${h.currency ?? ""}`}>
              <Td className="font-mono">{h.hotel}</Td>
              <Td className={num}>{h.offers}</Td>
              <Td className={num}>{h.roomTypes}</Td>
              {onRequestColumn ? <Td className={num}>{h.onRequest}</Td> : null}
              <Price range={h.RO} part="min" />
              <Price range={h.RO} part="max" />
              <Price range={h.BB} part="min" />
              <Price range={h.BB} part="max" />
              <Td className="font-mono">{h.currency ?? "—"}</Td>
            </Tr>
          ))}
          {s.noRates.map((id) => (
            <Tr key={`none-${id}`}>
              <Td className="font-mono">{id}</Td>
              <Td colSpan={hotelColumns} className="text-ink-subtle">
                No rates
              </Td>
            </Tr>
          ))}
        </Table>
      ) : null}

      <HowRead rule={result.rule} notes={result.notes} />
    </div>
  );
}
