"use client";

import { cn } from "@/components/ui/cn";

export function Switch({
  checked,
  onChange,
  label,
  disabled = false,
}: {
  checked: boolean;
  onChange: (checked: boolean) => void;
  label: string;
  disabled?: boolean;
}) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      aria-label={label}
      disabled={disabled}
      onClick={() => onChange(!checked)}
      className={cn(
        "inline-flex h-[18px] w-[34px] shrink-0 items-center rounded-full p-0.5 transition-colors duration-150 disabled:cursor-not-allowed disabled:opacity-60",
        checked ? "bg-accent" : "bg-line-strong",
      )}
    >
      <span className={cn("size-[14px] rounded-full bg-white shadow-sm transition-transform duration-150", checked ? "translate-x-4" : "translate-x-0")} />
    </button>
  );
}
