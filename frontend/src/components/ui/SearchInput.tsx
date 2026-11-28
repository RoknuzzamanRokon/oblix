import { Search } from "lucide-react";
import type { InputHTMLAttributes } from "react";

import { cn } from "@/components/ui/cn";

export function SearchInput({ className, ...props }: InputHTMLAttributes<HTMLInputElement>) {
  return (
    <label className={cn("flex w-72 max-w-full items-center gap-2 rounded-lg border border-line-field bg-surface px-2.5 py-1.5 text-ink-subtle focus-within:border-accent/70", className)}>
      <Search size={14} strokeWidth={2} aria-hidden />
      <input {...props} className="min-w-0 flex-1 bg-transparent text-[13px] text-ink outline-none placeholder:text-ink-faint" />
    </label>
  );
}
