"use client";

import { forwardRef } from "react";
import Link from "next/link";
import { Loader2 } from "lucide-react";
import { cn } from "@/lib/format";

type Variant = "primary" | "secondary" | "ghost" | "danger" | "outline";
type Size = "sm" | "md" | "lg" | "icon";

const variants: Record<Variant, string> = {
  primary:
    "border border-white/70 bg-bone-50 text-ink-950 shadow-[0_1px_0_rgba(255,255,255,0.65)_inset] hover:bg-white focus-visible:ring-accent-300/50",
  secondary:
    "border border-white/[0.11] bg-white/[0.035] text-bone-100 hover:border-white/[0.18] hover:bg-white/[0.065] focus-visible:ring-white/20",
  outline:
    "border border-accent-400/35 bg-accent-400/[0.07] text-accent-100 hover:bg-accent-400/[0.13] focus-visible:ring-accent-300/40",
  ghost: "text-bone-400 hover:bg-white/[0.05] hover:text-bone-50 focus-visible:ring-white/20",
  danger:
    "border border-rose-400/25 bg-rose-500/[0.08] text-rose-200 hover:bg-rose-500/[0.14] focus-visible:ring-rose-400/40",
};

const sizes: Record<Size, string> = {
  sm: "h-8 px-3 text-xs gap-1.5 rounded-[9px]",
  md: "h-9 px-3.5 text-[13px] gap-2 rounded-[10px]",
  lg: "h-11 px-5 text-sm gap-2 rounded-[11px]",
  icon: "h-8 w-8 rounded-[9px]",
};

export interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant;
  size?: Size;
  loading?: boolean;
}

export const Button = forwardRef<HTMLButtonElement, ButtonProps>(function Button(
  { className, variant = "secondary", size = "md", loading = false, children, disabled, ...props },
  ref,
) {
  return (
    <button
      ref={ref}
      className={cn(
        "inline-flex select-none items-center justify-center whitespace-nowrap font-medium transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 disabled:cursor-not-allowed disabled:opacity-50",
        variants[variant],
        sizes[size],
        className,
      )}
      disabled={disabled || loading}
      {...props}
    >
      {loading ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : null}
      {children}
    </button>
  );
});

export function ButtonLink({
  href,
  className,
  variant = "secondary",
  size = "md",
  children,
}: {
  href: string;
  className?: string;
  variant?: Variant;
  size?: Size;
  children: React.ReactNode;
}) {
  return (
    <Link
      href={href}
      className={cn(
        "inline-flex select-none items-center justify-center whitespace-nowrap font-medium transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2",
        variants[variant],
        sizes[size],
        className,
      )}
    >
      {children}
    </Link>
  );
}
