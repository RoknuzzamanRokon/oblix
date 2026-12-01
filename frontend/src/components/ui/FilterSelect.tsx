"use client";

import { ChevronDown } from "lucide-react";

import { cn } from "@/components/ui/cn";

/** Dashed filter chip backed by a native select. Empty value = no filter. */
export function FilterSelect({
  label,
  value,
  onChange,
  options,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  options: { value: string; label: string }[];
}) {
  const current = options.find((o) => o.value === value);
  return (
    <label
      className={cn(
        "relative inline-flex items-center gap-1.5 rounded-lg border border-dashed bg-surface px-2.5 py-1 text-[13px] text-ink-subtle transition-colors hover:text-ink-muted",
        value ? "border-line-hover" : "border-line-field",
      )}
    >
      {label}
      {current && value ? <span className="text-ink">: {current.label}</span> : null}
      <ChevronDown size={13} aria-hidden />
      <select
        aria-label={label}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="absolute inset-0 cursor-pointer opacity-0"
      >
        <option value="">Any {label.toLowerCase()}</option>
        {options.map((o) => (
          <option key={o.value} value={o.value}>
            {o.label}
          </option>
        ))}
      </select>
    </label>
  );
}
