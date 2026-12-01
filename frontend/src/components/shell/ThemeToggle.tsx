"use client";

import { Moon, Sun, type LucideIcon } from "lucide-react";
import { useSyncExternalStore } from "react";

import { cn } from "@/components/ui/cn";
import { DEFAULT_THEME, chooseTheme, shownTheme, type Theme } from "@/lib/theme";

const OPTIONS: { value: Theme; label: string; icon: LucideIcon }[] = [
  { value: "dark", label: "Dark", icon: Moon },
  { value: "light", label: "Light", icon: Sun },
];

function subscribe(onChange: () => void): () => void {
  const observer = new MutationObserver(onChange);
  observer.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
  return () => observer.disconnect();
}

function serverTheme(): Theme {
  return DEFAULT_THEME;
}

/** Dark / light switch in the page header. The choice is kept in this browser. */
export function ThemeToggle() {
  const theme = useSyncExternalStore(subscribe, shownTheme, serverTheme);
  return (
    <div role="radiogroup" aria-label="Theme" className="inline-flex gap-0.5 rounded-full border border-line-field bg-field p-[3px] text-[12.5px]">
      {OPTIONS.map(({ value, label, icon: Icon }) => {
        const on = value === theme;
        return (
          <button
            key={value}
            type="button"
            role="radio"
            aria-checked={on}
            onClick={() => chooseTheme(value)}
            className={cn(
              "inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 transition-colors",
              on ? "bg-selected text-ink" : "text-ink-subtle hover:text-ink-muted",
            )}
          >
            <Icon size={13} strokeWidth={2} aria-hidden />
            {label}
          </button>
        );
      })}
    </div>
  );
}
