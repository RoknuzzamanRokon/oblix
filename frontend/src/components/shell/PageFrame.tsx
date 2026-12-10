import Link from "next/link";
import { Fragment, type ReactNode } from "react";

import { ThemeToggle } from "@/components/shell/ThemeToggle";
import { cn } from "@/components/ui/cn";

export type Crumb = { label: string; href?: string; mono?: boolean };

/** Top bar with breadcrumbs, page actions and the theme switch (it stays at the top while the page scrolls),
    then the page body, as wide as the screen. */
export function PageFrame({
  crumbs,
  actions,
  children,
}: {
  crumbs: Crumb[];
  actions?: ReactNode;
  children: ReactNode;
}) {
  return (
    <>
      <header className="sticky top-0 z-20 flex flex-wrap items-center gap-3 border-b border-line-frame bg-canvas px-7 py-3 text-[13px]">
        <nav aria-label="Breadcrumb" className="flex min-w-0 items-center gap-2 text-ink-subtle">
          {crumbs.map((c, i) => {
            const last = i === crumbs.length - 1;
            return (
              <Fragment key={`${c.label}-${i}`}>
                {i > 0 ? <span aria-hidden>/</span> : null}
                {c.href && !last ? (
                  <Link href={c.href} className={cn("transition-colors hover:text-ink", c.mono && "font-mono")}>
                    {c.label}
                  </Link>
                ) : (
                  <span aria-current={last ? "page" : undefined} className={cn("truncate text-ink", c.mono && "font-mono")}>
                    {c.label}
                  </span>
                )}
              </Fragment>
            );
          })}
        </nav>
        <div className="ml-auto flex items-center gap-3">
          {actions ? <div className="flex items-center gap-2">{actions}</div> : null}
          <ThemeToggle />
        </div>
      </header>
      <div className="flex w-full flex-col gap-6 px-7 pt-7 pb-12">{children}</div>
    </>
  );
}

/** Main + side column layout used on detail pages. */
export function Columns({ main, side }: { main: ReactNode; side: ReactNode }) {
  return (
    <div className="flex flex-wrap items-start gap-6">
      <div className="flex min-w-0 flex-[2_1_520px] flex-col gap-6">{main}</div>
      <div className="flex min-w-0 flex-[1_1_280px] flex-col gap-6">{side}</div>
    </div>
  );
}
