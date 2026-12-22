import Link from "next/link";
import { cn } from "@/lib/format";

export function OrbitMark({ className }: { className?: string }) {
  return (
    <span
      className={cn(
        "relative inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-[10px] border border-accent-400/25 bg-gradient-to-br from-accent-500/25 via-accent-600/10 to-transparent text-accent-300 shadow-[inset_0_1px_0_rgba(255,255,255,0.08)]",
        className,
      )}
    >
      <svg viewBox="0 0 32 32" fill="none" className="h-5 w-5" aria-hidden="true">
        <ellipse
          cx="16"
          cy="16"
          rx="12.5"
          ry="5.6"
          transform="rotate(-28 16 16)"
          stroke="currentColor"
          strokeWidth="1.5"
          opacity="0.85"
        />
        <circle cx="16" cy="16" r="3.1" fill="currentColor" />
        <circle cx="26.2" cy="10.2" r="1.9" fill="#c4b5fd" />
      </svg>
    </span>
  );
}

export function OrbitLogo({
  href = "/overview",
  compact = false,
}: {
  href?: string;
  compact?: boolean;
}) {
  return (
    <Link href={href} className="group inline-flex items-center gap-2.5">
      <OrbitMark />
      {!compact ? (
        <span className="flex flex-col leading-none">
          <span className="text-[15px] font-semibold tracking-tight text-white">Orbit</span>
          <span className="mt-1 text-[10px] font-medium uppercase tracking-[0.16em] text-zinc-500">
            Operating Agent
          </span>
        </span>
      ) : null}
    </Link>
  );
}
