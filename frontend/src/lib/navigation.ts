export type NavItem = {
  label: string;
  href: string;
  /** False until the page exists; rendered as "soon". */
  ready: boolean;
  /** Permission required to see the item. */
  permission?: string;
};

export type NavSection = { title: string; items: NavItem[] };

export const NAVIGATION: NavSection[] = [
  { title: "Overview", items: [{ label: "Dashboard", href: "/", ready: true }] },
  {
    title: "Registry",
    items: [
      { label: "Clients", href: "/clients", ready: true, permission: "clients.read" },
      { label: "Suppliers", href: "/suppliers", ready: true, permission: "suppliers.read" },
    ],
  },
  {
    title: "Connections",
    items: [
      { label: "Connections", href: "/connections", ready: true, permission: "profiles.read" },
      { label: "Client Tokens", href: "/tokens", ready: true, permission: "tokens.read" },
    ],
  },
  {
    title: "Governance",
    items: [
      { label: "Audit Logs", href: "/audit-logs", ready: true, permission: "audit.read" },
      { label: "Administrators", href: "/admins", ready: true, permission: "admins.read" },
    ],
  },
];
