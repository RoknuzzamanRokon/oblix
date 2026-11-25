"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

import { useAuth } from "@/features/auth/AuthProvider";
import { NAVIGATION } from "@/lib/navigation";

function isActive(pathname: string, href: string): boolean {
  return href === "/" ? pathname === "/" : pathname === href || pathname.startsWith(`${href}/`);
}

export function Sidebar() {
  const pathname = usePathname();
  const { admin, can, logout } = useAuth();

  const sections = NAVIGATION.map((s) => ({
    ...s,
    items: s.items.filter((i) => !i.permission || can(i.permission)),
  })).filter((s) => s.items.length > 0);

  return (
    <aside className="sticky top-0 flex h-screen w-60 shrink-0 flex-col bg-ink-950 text-slate-300">
      <div className="flex items-center gap-3 px-5 py-5">
        <span className="grid size-8 place-items-center rounded-lg bg-ink-800 ring-1 ring-core-500/40">
          <span className="size-3 rounded-full border-2 border-core-400" />
        </span>
        <div className="leading-tight">
          <p className="text-sm font-semibold tracking-[0.2em] text-white">OBLIX</p>
          <p className="text-[11px] text-slate-500">The Hidden Core</p>
        </div>
      </div>

      <nav className="flex-1 space-y-6 overflow-y-auto px-3 py-2" aria-label="Main">
        {sections.map((section) => (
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

      <div className="border-t border-ink-800 px-4 py-4">
        <p className="truncate text-sm font-medium text-white">{admin.full_name}</p>
        <p className="truncate text-xs text-slate-500">{admin.email}</p>
        <p className="mt-1 text-[11px] uppercase tracking-wide text-core-400">{admin.roles.join(", ")}</p>
        <button
          type="button"
          onClick={() => void logout()}
          className="mt-3 w-full rounded-md border border-ink-700 px-2 py-1.5 text-xs text-slate-300 transition-colors hover:bg-ink-800 hover:text-white"
        >
          Sign out
        </button>
      </div>
    </aside>
  );
}
