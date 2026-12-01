import type { Metadata, Viewport } from "next";
import "@fontsource-variable/inter";
import "@fontsource-variable/jetbrains-mono";
import "./globals.css";

import { ThemeSync } from "@/components/shell/ThemeSync";
import { DEFAULT_THEME, THEME_SCRIPT } from "@/lib/theme";

export const metadata: Metadata = {
  title: { default: "OBLIX", template: "%s · OBLIX" },
  description: "OBLIX — The Hidden Core. Centralized supplier connection platform.",
  robots: { index: false, follow: false },
};

export const viewport: Viewport = { themeColor: "#08090a", colorScheme: "dark light" };

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    // The <head> script may change data-theme before React hydrates.
    <html lang="en" data-theme={DEFAULT_THEME} className="h-full" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: THEME_SCRIPT }} />
      </head>
      <body className="min-h-full font-sans">
        {children}
        <ThemeSync />
      </body>
    </html>
  );
}
