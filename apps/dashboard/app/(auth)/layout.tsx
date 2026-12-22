import { CheckCircle2, Cloud, Plug, ShieldCheck } from "lucide-react";
import { OrbitLogo } from "@/components/layout/Logo";

const POINTS = [
  {
    icon: Cloud,
    title: "Persistent cloud execution",
    text: "Tasks keep running on Orbit's Sprite after the browser closes.",
  },
  {
    icon: Plug,
    title: "Real connected tools",
    text: "Calls flow through Sprites Connectors — credentials never enter Orbit.",
  },
  {
    icon: ShieldCheck,
    title: "Controlled autonomy",
    text: "External writes pause for explicit, action-bound approval.",
  },
];

export default function AuthLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="relative min-h-screen overflow-hidden">
      <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(800px_500px_at_15%_10%,rgba(124,58,237,0.14),transparent_60%)]" />
      <div className="relative mx-auto flex min-h-screen w-full max-w-[1320px] flex-col lg:flex-row">
        <section className="hidden flex-1 flex-col justify-between border-r border-white/[0.06] px-12 py-12 lg:flex xl:px-16">
          <OrbitLogo href="/login" />
          <div className="max-w-md">
            <div className="mb-5 inline-flex items-center gap-2 rounded-full border border-white/[0.08] bg-white/[0.025] px-3 py-1 text-[11px] font-medium text-zinc-400">
              <CheckCircle2 className="h-3.5 w-3.5 text-accent-300" />
              Personal operating agent
            </div>
            <h1 className="text-4xl font-semibold leading-[1.12] tracking-tight text-white">
              Give Orbit a goal.
              <br />
              <span className="text-zinc-500">It handles the rest.</span>
            </h1>
            <p className="mt-5 text-[15px] leading-relaxed text-zinc-400">
              Orbit plans the work, executes bounded steps with real tools, remembers what
              matters, and reports back — even if you close the tab.
            </p>
            <div className="mt-9 space-y-5">
              {POINTS.map((point) => {
                const Icon = point.icon;
                return (
                  <div key={point.title} className="flex items-start gap-3.5">
                    <div className="mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-white/[0.07] bg-white/[0.03] text-accent-300">
                      <Icon className="h-4 w-4" />
                    </div>
                    <div>
                      <div className="text-sm font-medium text-zinc-200">{point.title}</div>
                      <div className="mt-0.5 text-[13px] leading-relaxed text-zinc-500">
                        {point.text}
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
          <p className="text-xs text-zinc-600">
            Fly.io Hack-mas 2026 · Your work doesn&apos;t stop when you close the tab.
          </p>
        </section>
        <section className="flex flex-1 items-center justify-center px-5 py-10 sm:px-10">
          <div className="w-full max-w-sm">
            <div className="mb-8 flex justify-center lg:hidden">
              <OrbitLogo href="/login" />
            </div>
            {children}
          </div>
        </section>
      </div>
    </div>
  );
}
