"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

import { NAVIGATION } from "@/lib/navigation";

function isActive(pathname: string, href: string): boolean {
  return href === "/" ? pathname === "/" : pathname === href || pathname.startsWith(`${href}/`);
}

export function Sidebar() {
  const pathname = usePathname();

  return (
    <aside className="flex w-60 shrink-0 flex-col bg-ink-950 text-slate-300">
      <div className="flex items-center gap-3 px-5 py-5">
        <span className="grid size-8 place-items-center rounded-lg bg-ink-800 ring-1 ring-core-500/40">
          <span className="size-3 rounded-full border-2 border-core-400" />
        </span>
        <div className="leading-tight">
          <p className="text-sm font-semibold tracking-[0.2em] text-white">OBLIX</p>
          <p className="text-[11px] text-slate-500">The Hidden Core</p>
        </div>
      </div>

      <nav className="flex-1 space-y-6 px-3 py-2" aria-label="Main">
        {NAVIGATION.map((section) => (
          <div key={section.title}>
            <p className="px-2 pb-2 text-[11px] font-medium uppercase tracking-wider text-slate-500">
              {section.title}
            </p>
            <ul className="space-y-0.5">
              {section.items.map((item) => {
                if (!item.ready) {
                  return (
                    <li key={item.href}>
                      <span className="flex items-center justify-between rounded-md px-2 py-1.5 text-sm text-slate-600">
                        {item.label}
                        <span className="text-[10px] uppercase tracking-wide">soon</span>
                      </span>
                    </li>
                  );
                }
                const active = isActive(pathname, item.href);
                return (
                  <li key={item.href}>
                    <Link
                      href={item.href}
                      aria-current={active ? "page" : undefined}
                      className={`block rounded-md px-2 py-1.5 text-sm transition-colors ${
                        active
                          ? "bg-ink-800 text-white ring-1 ring-inset ring-core-500/30"
                          : "hover:bg-ink-900 hover:text-white"
                      }`}
                    >
                      {item.label}
                    </Link>
                  </li>
                );
              })}
            </ul>
          </div>
        ))}
      </nav>

      <p className="px-5 py-4 text-[11px] text-slate-600">v0.1.0 · local</p>
    </aside>
  );
}
