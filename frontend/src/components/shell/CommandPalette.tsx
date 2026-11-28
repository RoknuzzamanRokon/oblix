"use client";

import { CornerDownLeft } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useMemo, useRef, useState } from "react";

import { cn } from "@/components/ui/cn";
import type { NavItem } from "@/lib/navigation";

/** Quick jump between pages (⌘K / Ctrl+K). */
export function CommandPalette({ open, onClose, items }: { open: boolean; onClose: () => void; items: NavItem[] }) {
  const router = useRouter();
  const ref = useRef<HTMLDialogElement>(null);
  const [query, setQuery] = useState("");
  const [index, setIndex] = useState(0);

  const results = useMemo(() => {
    const q = query.trim().toLowerCase();
    return q ? items.filter((i) => i.label.toLowerCase().includes(q)) : items;
  }, [items, query]);

  useEffect(() => {
    const dialog = ref.current;
    if (!dialog) return;
    if (open && !dialog.open) dialog.showModal();
    if (!open && dialog.open) dialog.close();
  }, [open]);

  function go(item: NavItem | undefined) {
    if (!item) return;
    onClose();
    setQuery("");
    setIndex(0);
    router.push(item.href);
  }

  return (
    <dialog
      ref={ref}
      onClose={onClose}
      onCancel={onClose}
      aria-label="Jump to page"
      className="m-auto mt-[15vh] w-full max-w-md rounded-xl border border-[#2a2c31] bg-[#121315] p-0 text-ink shadow-[0_24px_60px_rgba(0,0,0,0.55)] backdrop:bg-[rgba(1,1,2,0.6)]"
    >
      {open ? (
        <div className="flex flex-col">
          <input
            autoFocus
            value={query}
            onChange={(e) => {
              setQuery(e.target.value);
              setIndex(0);
            }}
            onKeyDown={(e) => {
              if (e.key === "ArrowDown") {
                e.preventDefault();
                setIndex((i) => Math.min(i + 1, results.length - 1));
              } else if (e.key === "ArrowUp") {
                e.preventDefault();
                setIndex((i) => Math.max(i - 1, 0));
              } else if (e.key === "Enter") {
                e.preventDefault();
                go(results[index]);
              }
            }}
            placeholder="Jump to…"
            aria-label="Jump to page"
            className="border-b border-line bg-transparent px-4 py-3 text-sm outline-none placeholder:text-ink-faint"
          />
          <ul className="max-h-72 overflow-y-auto p-1.5" role="listbox">
            {results.length === 0 ? <li className="px-3 py-6 text-center text-[13px] text-ink-subtle">No pages match.</li> : null}
            {results.map((item, i) => (
              <li key={item.href} role="option" aria-selected={i === index}>
                <button
                  type="button"
                  onMouseEnter={() => setIndex(i)}
                  onClick={() => go(item)}
                  className={cn("flex w-full items-center gap-2.5 rounded-md px-3 py-2 text-left text-[13px]", i === index ? "bg-overlay text-ink" : "text-ink-soft")}
                >
                  <item.icon size={15} strokeWidth={1.8} aria-hidden />
                  {item.label}
                  {i === index ? <CornerDownLeft size={13} className="ml-auto text-ink-subtle" aria-hidden /> : null}
                </button>
              </li>
            ))}
          </ul>
        </div>
      ) : null}
    </dialog>
  );
}
