import type { ReactNode, TdHTMLAttributes, ThHTMLAttributes } from "react";

import { cn } from "@/components/ui/cn";

/** Plain table for use inside a flush Card (or standalone with a frame). */
export function Table({ head, children, framed = false }: { head: ReactNode; children: ReactNode; framed?: boolean }) {
  const table = (
    <div className="overflow-x-auto">
      <table className="w-full border-collapse text-[13px]">
        <thead className="text-left text-xs text-ink-subtle">{head}</thead>
        <tbody>{children}</tbody>
      </table>
    </div>
  );
  return framed ? <div className="overflow-hidden rounded-xl border border-line bg-surface">{table}</div> : table;
}

export function Th({ children, className = "", ...props }: ThHTMLAttributes<HTMLTableCellElement>) {
  return (
    <th className={cn("px-3 py-2.5 font-medium whitespace-nowrap first:pl-5 last:pr-5", className)} {...props}>
      {children}
    </th>
  );
}

export function Td({ children, className = "", ...props }: TdHTMLAttributes<HTMLTableCellElement>) {
  return (
    <td className={cn("px-3 py-2.5 align-middle first:pl-5 last:pr-5", className)} {...props}>
      {children}
    </td>
  );
}

export function Tr({ children, className = "", highlight = false }: { children: ReactNode; className?: string; highlight?: boolean }) {
  return (
    <tr className={cn("border-t border-line-soft transition-colors hover:bg-raised", highlight && "bg-warn/5", className)}>{children}</tr>
  );
}

/** Two stacked lines: a primary value and a muted secondary line. */
export function TwoLine({ primary, secondary, mono = false }: { primary: ReactNode; secondary?: ReactNode; mono?: boolean }) {
  return (
    <div className="flex min-w-0 flex-col leading-snug">
      <span className={cn("text-ink", mono && "font-mono text-[13px]")}>{primary}</span>
      {secondary ? <span className="text-xs text-ink-subtle">{secondary}</span> : null}
    </div>
  );
}
