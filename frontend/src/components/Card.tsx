import type { ReactNode } from "react";

import { cn } from "@/components/ui/cn";

type Props = {
  title?: string;
  meta?: ReactNode;
  action?: ReactNode;
  /** Body touches the card edges (tables, lists) and the header gets a divider. */
  flush?: boolean;
  className?: string;
  children: ReactNode;
};

export function Card({ title, meta, action, flush = false, className, children }: Props) {
  const hasHeader = Boolean(title || meta || action);
  return (
    <section className={cn("overflow-hidden rounded-xl border border-line bg-surface", className)}>
      {hasHeader ? (
        <div className={cn("flex flex-wrap items-center gap-x-3 gap-y-1 px-5 py-4", flush && "border-b border-line")}>
          {title ? <h2 className="text-sm font-medium text-ink">{title}</h2> : null}
          {meta ? <span className="text-xs text-ink-subtle">{meta}</span> : null}
          {action ? <div className="ml-auto flex items-center gap-2">{action}</div> : null}
        </div>
      ) : null}
      {flush ? children : <div className={cn("px-5 pb-5", !hasHeader && "pt-5")}>{children}</div>}
    </section>
  );
}
