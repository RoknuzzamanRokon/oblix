export type NavItem = {
  label: string;
  href: string;
  /** False until the page exists; rendered as "soon". */
  ready: boolean;
};

export type NavSection = { title: string; items: NavItem[] };

export const NAVIGATION: NavSection[] = [
  { title: "Overview", items: [{ label: "Dashboard", href: "/", ready: true }] },
  {
    title: "Registry",
    items: [
      { label: "Clients", href: "/clients", ready: false },
      { label: "Suppliers", href: "/suppliers", ready: false },
    ],
  },
  {
    title: "Connections",
    items: [
      { label: "Connections", href: "/connections", ready: false },
      { label: "Client Tokens", href: "/tokens", ready: false },
    ],
  },
  {
    title: "Governance",
    items: [
      { label: "Audit Logs", href: "/audit-logs", ready: false },
      { label: "Administrators", href: "/admins", ready: false },
    ],
  },
];
