import Link from "next/link";
import { OrbitLogo } from "@/components/layout/Logo";

const NOTES = [
  {
    label: "Runtime",
    body: "Tasks keep running on the Fly.io Machine after the browser is gone.",
  },
  {
    label: "Approval",
    body: "External writes wait until you approve the exact action and target.",
  },
  {
    label: "Memory",
    body: "Approved context and task outcomes carry across sessions.",
  },
];

export default function AuthLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="landing-shell min-h-screen text-bone-100">
      <div className="flex h-16 items-center justify-between border-b border-white/[0.06] px-5 sm:px-8 lg:hidden">
        <OrbitLogo href="/" />
        <Link href="/" className="text-[13px] text-bone-400 transition hover:text-bone-50">
          Back home
        </Link>
      </div>

      <div className="mx-auto grid min-h-[calc(100vh-64px)] w-full max-w-[1560px] lg:min-h-screen lg:grid-cols-[1.06fr_0.94fr]">
        <aside className="relative hidden flex-col justify-between overflow-hidden px-12 py-11 lg:flex xl:px-16">
          <svg
            viewBox="0 0 1000 900"
            fill="none"
            aria-hidden="true"
            className="pointer-events-none absolute -bottom-56 -left-32 h-auto w-[980px] opacity-80"
          >
            <ellipse
              cx="500"
              cy="450"
              rx="455"
              ry="196"
              transform="rotate(-24 500 450)"
              stroke="rgba(154,134,255,0.22)"
              strokeWidth="1.1"
            />
            <ellipse
              cx="500"
              cy="450"
              rx="330"
              ry="132"
              transform="rotate(-24 500 450)"
              stroke="rgba(239,234,224,0.07)"
              strokeWidth="1"
            />
            <circle cx="846" cy="192" r="5" fill="#B9ABFF" />
          </svg>

          <div className="relative">
            <OrbitLogo href="/" />
          </div>

          <div className="relative max-w-[560px] py-10">
            <h1 className="font-display text-[clamp(4.1rem,6.4vw,6rem)] font-normal leading-[0.87] tracking-[-0.015em] text-bone-50">
              Close the tab.
              <br />
              <span className="italic text-bone-100">It keeps running.</span>
            </h1>
            <p className="mt-7 max-w-[30rem] text-[15px] leading-[1.75] text-bone-400">
              Sign in to see what finished, what is waiting for your approval, and
              what is queued next.
            </p>

            <div className="mt-10 max-w-[430px] border-t border-white/10">
              {NOTES.map((note) => (
                <div
                  key={note.label}
                  className="grid grid-cols-[86px_1fr] gap-4 border-b border-white/10 py-4"
                >
                  <span className="text-[12.5px] font-medium text-bone-100">
                    {note.label}
                  </span>
                  <span className="text-[12.5px] leading-relaxed text-bone-500">
                    {note.body}
                  </span>
                </div>
              ))}
            </div>
          </div>

          <p className="relative text-[11.5px] text-bone-600">
            Orbit · Built for Fly.io Hack-mas 2026
          </p>
        </aside>

        <main className="flex items-center justify-center border-white/[0.06] px-5 py-12 sm:px-10 lg:border-l lg:px-14 lg:py-16">
          <div className="w-full max-w-[392px]">{children}</div>
        </main>
      </div>
    </div>
  );
}
