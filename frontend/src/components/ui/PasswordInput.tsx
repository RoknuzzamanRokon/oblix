"use client";

import { Eye, EyeOff } from "lucide-react";
import { useState, type InputHTMLAttributes } from "react";

import { cn } from "@/components/ui/cn";
import { inputClass } from "@/components/ui/Field";

/** Password field with a show/hide toggle button. */
export function PasswordInput({
  className,
  inputClassName,
  ...props
}: Omit<InputHTMLAttributes<HTMLInputElement>, "type"> & { inputClassName?: string }) {
  const [visible, setVisible] = useState(false);
  const label = visible ? "Hide password" : "Show password";
  const Icon = visible ? EyeOff : Eye;
  return (
    <div className={cn("relative", className)}>
      <input {...props} type={visible ? "text" : "password"} className={cn(inputClass, "pr-9", inputClassName)} />
      <button
        type="button"
        onClick={() => setVisible((v) => !v)}
        disabled={props.disabled}
        aria-label={label}
        aria-pressed={visible}
        aria-controls={props.id}
        title={label}
        className="absolute top-1/2 right-1 -translate-y-1/2 rounded-md p-1.5 text-ink-subtle transition-colors hover:bg-overlay hover:text-ink focus-visible:bg-overlay focus-visible:text-ink focus-visible:outline-none disabled:pointer-events-none"
      >
        <Icon size={14} aria-hidden />
      </button>
    </div>
  );
}
