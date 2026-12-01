"use client";

import { LogOut, Search } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useMemo, useState } from "react";

import { CommandPalette } from "@/components/shell/CommandPalette";
import { LogoMark } from "@/components/shell/Logo";
import { cn } from "@/components/ui/cn";
import { useAuth } from "@/features/auth/AuthProvider";
import { useApi } from "@/lib/hooks/useApi";
import { GOVERNANCE_NAV, MAIN_NAV, type NavItem, isActive } from "@/lib/navigation";
import type { DashboardSummary } from "@/types/governance";

function NavLink({ item, active, count }: { item: NavItem; active: boolean; count?: number }) {
  return (
    <Link
      href={item.href}
      aria-current={active ? "page" : undefined}
      className={cn(
        "flex items-center gap-2.5 rounded-md px-2.5 py-1.5 text-[13.5px] transition-colors",
        active ? "bg-overlay text-ink shadow-[inset_0_0_0_1px_var(--color-line-strong)]" : "text-ink-soft hover:bg-nav-hover hover:text-ink",
      )}
    >
      <item.icon size={16} strokeWidth={1.8} aria-hidden />
      {item.label}
      {count !== undefined ? <span className={cn("ml-auto text-xs tabular", active ? "text-ink-subtle" : "text-ink-faint")}>{count}</span> : null}
    </Link>
  );
}

export function Sidebar() {
  const pathname = usePathname();
  const { admin, can, logout } = useAuth();
  const [paletteOpen, setPaletteOpen] = useState(false);
  const summary = useApi<DashboardSummary>(can("dashboard.read") ? "/api/v1/admin/dashboard" : null);

  const main = MAIN_NAV.filter((i) => !i.permission || can(i.permission));
  const governance = GOVERNANCE_NAV.filter((i) => !i.permission || can(i.permission));
  const all = useMemo(() => [...main, ...governance], [main, governance]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setPaletteOpen((o) => !o);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const counts = summary.data
    ? { clients: summary.data.clients.total, suppliers: summary.data.suppliers.total, connections: summary.data.connections.total }
    : null;
  const initials = admin.full_name
    .split(/\s+/)
    .slice(0, 2)
    .map((w) => w.charAt(0).toUpperCase())
    .join("");

  return (
    <aside className="flex w-full flex-col gap-4 border-b border-line-frame bg-sidebar px-2.5 py-3.5 md:sticky md:top-0 md:h-screen md:w-[232px] md:shrink-0 md:border-r md:border-b-0">
      <div className="flex items-center gap-2.5 px-2 py-1">
        <LogoMark />
        <div className="flex flex-col leading-tight">
          <span className="text-[13px] font-semibold tracking-[0.14em]">OBLIX</span>
          <span className="text-[11px] text-ink-subtle">The Hidden Core</span>
        </div>
      </div>

      <button
        type="button"
        onClick={() => setPaletteOpen(true)}
        className="flex items-center gap-2 rounded-lg border border-line-field bg-control px-2.5 py-1.5 text-left text-[13px] text-ink-subtle transition-colors hover:text-ink-muted"
      >
        <Search size={14} strokeWidth={2} aria-hidden />
        <span className="flex-1">Search or jump to…</span>
        <kbd className="rounded border border-line-dialog px-1.5 font-mono text-[11px]">⌘K</kbd>
      </button>

      <nav aria-label="Main" className="flex flex-col gap-0.5">
        {main.map((item) => (
          <NavLink key={item.href} item={item} active={isActive(pathname, item.href)} count={item.countKey && counts ? counts[item.countKey] : undefined} />
        ))}
      </nav>

      {governance.length > 0 ? (
        <div className="flex flex-col gap-0.5">
          <span className="px-2.5 pb-1 text-xs text-ink-faint">Governance</span>
          {governance.map((item) => (
            <NavLink key={item.href} item={item} active={isActive(pathname, item.href)} />
          ))}
        </div>
      ) : null}

      <div className="mt-auto flex items-center gap-2.5 border-t border-line-frame p-2.5 pb-0">
        <span className="grid size-7 shrink-0 place-items-center rounded-full bg-line-field text-xs font-semibold text-ink-muted" aria-hidden>
          {initials}
        </span>
        <div className="flex min-w-0 flex-col leading-tight">
          <span className="truncate text-[13px]">{admin.full_name}</span>
          <span className="truncate text-[11px] text-ink-subtle">{admin.roles.join(", ")}</span>
        </div>
        <button
          type="button"
          onClick={() => void logout()}
          className="ml-auto rounded-md p-1.5 text-ink-subtle transition-colors hover:bg-overlay hover:text-ink"
          aria-label="Sign out"
          title="Sign out"
        >
          <LogOut size={15} />
        </button>
      </div>

      <CommandPalette open={paletteOpen} onClose={() => setPaletteOpen(false)} items={all} />
    </aside>
  );
}
