import Link from "next/link";
import type { LucideIcon } from "lucide-react";
import type { ButtonHTMLAttributes, ReactNode } from "react";

import { cn } from "@/components/ui/cn";

type Variant = "primary" | "secondary" | "ghost" | "danger";
type Size = "sm" | "md";

const BASE =
  "inline-flex items-center justify-center gap-1.5 whitespace-nowrap rounded-lg font-medium transition-colors duration-150 disabled:cursor-not-allowed disabled:opacity-50";

const VARIANTS: Record<Variant, string> = {
  primary: "bg-accent text-white hover:bg-accent-hover",
  secondary: "border border-line-strong bg-[#111214] text-ink hover:bg-overlay",
  ghost: "text-ink-soft hover:bg-overlay hover:text-ink",
  danger: "text-err-text hover:bg-err/10",
};

const SIZES: Record<Size, string> = {
  sm: "h-7 px-2 text-[13px]",
  md: "h-8 px-3 text-[13px]",
};

export function buttonClass(variant: Variant = "secondary", size: Size = "md", className = ""): string {
  return cn(BASE, VARIANTS[variant], SIZES[variant === "ghost" || variant === "danger" ? "sm" : size], className);
}

type Props = ButtonHTMLAttributes<HTMLButtonElement> & { variant?: Variant; size?: Size; icon?: LucideIcon };

export function Button({ variant = "secondary", size = "md", icon: Icon, className = "", type = "button", children, ...props }: Props) {
  return (
    <button type={type} className={buttonClass(variant, size, className)} {...props}>
      {Icon ? <Icon size={14} strokeWidth={2} aria-hidden /> : null}
      {children}
    </button>
  );
}

export function ButtonLink({
  href,
  variant = "secondary",
  icon: Icon,
  className = "",
  children,
}: {
  href: string;
  variant?: Variant;
  icon?: LucideIcon;
  className?: string;
  children: ReactNode;
}) {
  return (
    <Link href={href} className={buttonClass(variant, "md", className)}>
      {Icon ? <Icon size={14} strokeWidth={2} aria-hidden /> : null}
      {children}
    </Link>
  );
}
