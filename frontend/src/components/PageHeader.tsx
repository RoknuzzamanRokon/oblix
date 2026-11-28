import type { ReactNode } from "react";

/** Page title block: H1 + meta line, actions on the right. */
export function PageHeader({ title, description, meta, actions }: { title: ReactNode; description?: ReactNode; meta?: ReactNode; actions?: ReactNode }) {
  return (
    <section className="flex flex-wrap items-end gap-x-6 gap-y-4">
      <div className="flex min-w-0 flex-col gap-2">
        <h1 className="text-[26px] leading-tight font-semibold tracking-[-0.02em] text-ink">{title}</h1>
        {description || meta ? (
          <div className="flex flex-wrap items-center gap-2 text-xs text-ink-subtle">
            {meta}
            {description ? <span>{description}</span> : null}
          </div>
        ) : null}
      </div>
      {actions ? <div className="ml-auto flex flex-wrap items-center gap-2">{actions}</div> : null}
    </section>
  );
}
