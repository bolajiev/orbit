import Link from "next/link";
import { cn } from "@/lib/format";

export function OrbitMark({ className }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 36 36"
      fill="none"
      aria-hidden="true"
      className={cn("h-7 w-7 shrink-0 text-accent-300", className)}
    >
      <ellipse
        cx="18"
        cy="18"
        rx="14.5"
        ry="6.2"
        transform="rotate(-30 18 18)"
        stroke="currentColor"
        strokeWidth="1.35"
        opacity="0.85"
      />
      <circle cx="18" cy="18" r="3.4" fill="currentColor" />
      <circle cx="29.6" cy="11.4" r="2.1" fill="#F7F4ED" />
      <circle cx="6.4" cy="25.2" r="0.9" fill="currentColor" opacity="0.5" />
    </svg>
  );
}

export function OrbitLogo({
  href = "/",
  compact = false,
  className,
}: {
  href?: string;
  compact?: boolean;
  className?: string;
}) {
  return (
    <Link
      href={href}
      className={cn("focus-ring group inline-flex items-center gap-2.5 rounded-lg", className)}
      aria-label="Orbit home"
    >
      <OrbitMark className="transition-transform duration-500 group-hover:rotate-[-12deg]" />
      {!compact ? (
        <span className="flex items-baseline gap-2">
          <span className="font-display text-[27px] leading-none tracking-[-0.01em] text-bone-50">
            Orbit
          </span>
          <span className="hidden text-[11px] font-medium tracking-[0.01em] text-bone-500 sm:inline">
            personal agent
          </span>
        </span>
      ) : null}
    </Link>
  );
}
