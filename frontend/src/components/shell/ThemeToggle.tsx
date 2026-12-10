"use client";

import { Moon, Sun } from "lucide-react";
import { useSyncExternalStore } from "react";

import { DEFAULT_THEME, chooseTheme, shownTheme, type Theme } from "@/lib/theme";

function subscribe(onChange: () => void): () => void {
  const observer = new MutationObserver(onChange);
  observer.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
  return () => observer.disconnect();
}

function serverTheme(): Theme {
  return DEFAULT_THEME;
}

/** One icon in the page header: it shows the theme a click switches to. The choice is kept in this browser. */
export function ThemeToggle() {
  const theme = useSyncExternalStore(subscribe, shownTheme, serverTheme);
  const next: Theme = theme === "dark" ? "light" : "dark";
  const Icon = next === "dark" ? Moon : Sun;
  const label = `Switch to ${next} theme`;
  return (
    <button
      type="button"
      onClick={() => chooseTheme(next)}
      aria-label={label}
      title={label}
      className="grid size-8 shrink-0 place-items-center rounded-lg border border-line-strong bg-control text-ink-soft transition-colors hover:bg-overlay hover:text-ink"
    >
      <Icon size={15} strokeWidth={2} aria-hidden />
    </button>
  );
}
