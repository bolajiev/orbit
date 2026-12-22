import Link from "next/link";
import { OrbitLogo } from "@/components/layout/Logo";

const STATUS_ROWS = [
  ["Runtime", "Continues on the Fly.io Machine after the browser closes."],
  ["Approval", "External writes wait for your approval on the exact action."],
  ["Memory", "Approved facts and task outcomes carry across sessions."],
];

export default function AuthLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="manual-shell min-h-screen">
      <header className="border-b-2 border-ink bg-bone-100">
        <div className="mx-auto flex h-16 max-w-[1440px] items-center justify-between px-4 sm:px-8">
          <OrbitLogo href="/" />
          <Link
            href="/"
            className="font-mono text-[10px] uppercase tracking-[0.06em] underline-offset-4 hover:underline"
          >
            Back to home
          </Link>
        </div>
      </header>

      <div className="mx-auto grid min-h-[calc(100vh-66px)] max-w-[1440px] lg:grid-cols-[1.06fr_0.94fr]">
        <aside className="hidden flex-col justify-between px-8 py-12 lg:flex xl:px-12">
          <div>
            <div className="inline-flex items-center gap-2 border-2 border-ink px-2.5 py-1.5 font-mono text-[10px] uppercase tracking-[0.05em]">
              <span className="h-2 w-2 animate-blink bg-signal-500" />
              Runtime online · Fly.io
            </div>
            <h1 className="type-wide mt-9 text-[clamp(4rem,6.6vw,6.4rem)] uppercase text-ink">
              Still
              <br />
              running.
            </h1>
            <p className="mt-7 max-w-[31rem] text-[15.5px] leading-[1.65] text-ink/80">
              Pick up the thread. Orbit kept the plan, the memory, the event log and the file
              while you were gone.
            </p>

            <div className="mt-10 max-w-[460px] border-2 border-ink">
              {STATUS_ROWS.map(([label, body]) => (
                <div
                  key={label}
                  className="grid grid-cols-[94px_1fr] border-b-2 border-ink last:border-b-0"
                >
                  <div className="border-r-2 border-ink bg-bone-100 px-3 py-3 font-mono text-[10px] uppercase tracking-[0.05em]">
                    {label}
                  </div>
                  <div className="px-3 py-3 text-[12.5px] leading-relaxed text-ink/80">
                    {body}
                  </div>
                </div>
              ))}
            </div>
          </div>

          <p className="font-mono text-[10px] uppercase tracking-[0.05em] text-ink/55">
            Orbit / Built for Fly.io Hack-mas 2026
          </p>
        </aside>

        <main className="flex items-center justify-center border-t-2 border-ink bg-ink px-5 py-12 text-bone-100 sm:px-10 lg:border-l-2 lg:border-t-0 lg:px-12 lg:py-16">
          <div className="w-full max-w-[390px]">{children}</div>
        </main>
      </div>
    </div>
  );
}
