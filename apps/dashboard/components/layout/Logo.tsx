import Link from "next/link";
import { cn } from "@/lib/format";

export function OrbitMark({ className }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 32 32"
      fill="none"
      aria-hidden="true"
      className={cn("h-7 w-7 shrink-0", className)}
    >
      <circle cx="15" cy="17" r="9.5" stroke="currentColor" strokeWidth="3.2" />
      <circle cx="15" cy="17" r="2.6" fill="currentColor" />
      <rect x="23" y="4" width="6" height="6" fill="#FF5C28" />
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
      className={cn(
        "focus-ring group inline-flex items-center gap-2 rounded-none text-current",
        className,
      )}
      aria-label="Orbit home"
    >
      <OrbitMark />
      {!compact ? (
        <span className="type-wide text-[25px] uppercase tracking-[-0.04em]">Orbit</span>
      ) : null}
    </Link>
  );
}
