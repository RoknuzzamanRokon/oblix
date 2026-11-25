import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: { default: "OBLIX", template: "%s · OBLIX" },
  description: "OBLIX — The Hidden Core. Centralized supplier connection platform.",
  robots: { index: false, follow: false },
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className="h-full">
      <body className="min-h-full font-sans">{children}</body>
    </html>
  );
}
