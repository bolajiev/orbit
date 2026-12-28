"use client";

import { forwardRef } from "react";
import Link from "next/link";
import { Loader2 } from "lucide-react";
import { cn } from "@/lib/format";

type Variant = "primary" | "secondary" | "ghost" | "danger" | "outline";
type Size = "sm" | "md" | "lg" | "icon";

const variants: Record<Variant, string> = {
  primary:
    "border border-signal-500 bg-signal-500 text-ink-950 hover:border-signal-400 hover:bg-signal-400 focus-visible:ring-signal-400/50",
  secondary:
    "border border-white/[0.16] bg-transparent text-bone-100 hover:border-white/30 hover:bg-white/[0.05] focus-visible:ring-white/20",
  outline:
    "border border-accent-500/70 bg-transparent text-accent-200 hover:bg-accent-500/10 focus-visible:ring-accent-400/50",
  ghost: "text-bone-400 hover:bg-white/[0.05] hover:text-bone-50 focus-visible:ring-white/20",
  danger:
    "border border-rose-400/35 bg-rose-500/[0.08] text-rose-200 hover:bg-rose-500/[0.15] focus-visible:ring-rose-400/40",
};

const sizes: Record<Size, string> = {
  sm: "h-8 px-3 text-[12px] gap-1.5 rounded-[3px]",
  md: "h-9 px-3.5 text-[13px] gap-2 rounded-[3px]",
  lg: "h-11 px-5 text-[13px] gap-2 rounded-[3px]",
  icon: "h-8 w-8 rounded-[3px]",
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
        "inline-flex select-none items-center justify-center whitespace-nowrap font-semibold transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 disabled:cursor-not-allowed disabled:opacity-50",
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
        "inline-flex select-none items-center justify-center whitespace-nowrap font-semibold transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2",
        variants[variant],
        sizes[size],
        className,
      )}
    >
      {children}
    </Link>
  );
}
