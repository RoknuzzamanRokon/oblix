"use client";

import { cn } from "@/components/ui/cn";

export type SegmentOption<T extends string> = { value: T; label: string; count?: number | string };

/** Pill segmented control (radio group). */
export function Segmented<T extends string>({
  options,
  value,
  onChange,
  label,
  disabled = false,
}: {
  options: SegmentOption<T>[];
  value: T;
  onChange: (value: T) => void;
  label: string;
  disabled?: boolean;
}) {
  return (
    <div role="radiogroup" aria-label={label} className="inline-flex gap-0.5 rounded-full border border-line-field bg-field p-[3px] text-[13px]">
      {options.map((o) => {
        const on = o.value === value;
        return (
          <button
            key={o.value}
            type="button"
            role="radio"
            aria-checked={on}
            disabled={disabled}
            onClick={() => onChange(o.value)}
            className={cn(
              "rounded-full px-3 py-1 transition-colors disabled:cursor-not-allowed",
              on ? "bg-[#1d1e21] text-ink" : "text-ink-subtle hover:text-ink-muted",
            )}
          >
            {o.label}
            {o.count !== undefined ? <span className={cn("ml-1 tabular", on ? "text-ink-subtle" : "text-ink-faint")}>{o.count}</span> : null}
          </button>
        );
      })}
    </div>
  );
}
