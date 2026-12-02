import { Activity, Building2, FlaskConical, KeyRound, LayoutDashboard, type LucideIcon, Network, ScrollText, ShieldCheck, Users } from "lucide-react";

export type NavItem = {
  key: string;
  label: string;
  href: string;
  icon: LucideIcon;
  /** Permission required to see the item. */
  permission?: string;
  /** Key in the dashboard summary used for the count badge. */
  countKey?: "clients" | "suppliers" | "connections";
};

export const MAIN_NAV: NavItem[] = [
  { key: "overview", label: "Overview", href: "/", icon: LayoutDashboard },
  { key: "clients", label: "Clients", href: "/clients", icon: Users, permission: "clients.read", countKey: "clients" },
  { key: "suppliers", label: "Suppliers", href: "/suppliers", icon: Building2, permission: "suppliers.read", countKey: "suppliers" },
  { key: "connections", label: "Connections", href: "/connections", icon: Network, permission: "profiles.read", countKey: "connections" },
  { key: "tokens", label: "Client tokens", href: "/tokens", icon: KeyRound, permission: "tokens.read" },
  { key: "traffic", label: "Live traffic", href: "/traffic", icon: Activity, permission: "clients.read" },
  // No permission: what the Playground can run is decided by the client token it is given.
  { key: "playground", label: "Playground", href: "/playground", icon: FlaskConical },
];

export const GOVERNANCE_NAV: NavItem[] = [
  { key: "audit", label: "Audit log", href: "/audit-logs", icon: ScrollText, permission: "audit.read" },
  { key: "admins", label: "Administrators", href: "/admins", icon: ShieldCheck, permission: "admins.read" },
];

export const ALL_NAV: NavItem[] = [...MAIN_NAV, ...GOVERNANCE_NAV];

export function isActive(pathname: string, href: string): boolean {
  return href === "/" ? pathname === "/" : pathname === href || pathname.startsWith(`${href}/`);
}
