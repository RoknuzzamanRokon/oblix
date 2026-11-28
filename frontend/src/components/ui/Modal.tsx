"use client";

import { X } from "lucide-react";
import { useEffect, useRef, type ReactNode } from "react";

export function Modal({
  open,
  title,
  description,
  onClose,
  children,
  wide = false,
}: {
  open: boolean;
  title: string;
  description?: ReactNode;
  onClose: () => void;
  children: ReactNode;
  wide?: boolean;
}) {
  const ref = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    const dialog = ref.current;
    if (!dialog) return;
    if (open && !dialog.open) dialog.showModal();
    if (!open && dialog.open) dialog.close();
  }, [open]);

  return (
    <dialog
      ref={ref}
      onClose={onClose}
      onCancel={onClose}
      className={`m-auto w-full ${wide ? "max-w-2xl" : "max-w-lg"} rounded-[14px] border border-[#2a2c31] bg-[#121315] p-0 text-ink shadow-[0_24px_60px_rgba(0,0,0,0.55)] backdrop:bg-[rgba(1,1,2,0.72)]`}
    >
      {open ? (
        <div className="flex flex-col gap-5 p-6">
          <div className="flex items-start gap-4">
            <div className="flex min-w-0 flex-col gap-1">
              <h2 className="text-lg font-semibold tracking-[-0.01em]">{title}</h2>
              {description ? <div className="text-[13px] text-ink-subtle">{description}</div> : null}
            </div>
            <button type="button" onClick={onClose} className="ml-auto rounded-md p-1 text-ink-subtle hover:bg-overlay hover:text-ink" aria-label="Close">
              <X size={16} />
            </button>
          </div>
          {children}
        </div>
      ) : null}
    </dialog>
  );
}
