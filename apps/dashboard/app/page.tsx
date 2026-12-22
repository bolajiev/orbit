import Link from "next/link";
import { OrbitLogo } from "@/components/layout/Logo";

const TRACK_BEFORE = [
  {
    time: "18:02",
    title: "Goal received",
    detail: "Research five robotics companies and compare what pricing is public.",
  },
  {
    time: "18:02",
    title: "Memory retrieved",
    detail: "Project context and reporting preferences pulled into the plan.",
  },
  {
    time: "18:02",
    title: "Plan written",
    detail: "Six bounded steps. Each one has a tool, timeout and retry limit.",
  },
];

const TRACK_AFTER = [
  {
    time: "18:04",
    title: "Research fetched",
    detail: "Five sources read. Claims extracted with URLs and retrieval timestamps.",
  },
  {
    time: "18:04",
    title: "Report generated",
    detail: "Claims cited inline. Unpublished pricing labeled unverified, not guessed.",
  },
  {
    time: "18:04",
    title: "Reminder scheduled",
    detail: "Follow-up persisted for tomorrow, 09:00 UTC. Nothing kept in memory only.",
  },
  {
    time: "18:04",
    title: "Task complete",
    detail: "Deliverable on disk. Every step and event recorded. Nothing to re-run.",
  },
];

const STEPS = [
  {
    n: "01",
    title: "State the outcome",
    body: "Write the goal the way you would hand it to a capable colleague. Attach a project when there is context worth carrying forward.",
  },
  {
    n: "02",
    title: "Let it plan and run",
    body: "Orbit recalls relevant memory, writes a structured plan, and works through it one step at a time. Read-only work moves on its own.",
  },
  {
    n: "03",
    title: "Return to a result",
    body: "External actions stop for your approval. Everything else finishes, persists, and leaves a deliverable you can open or download.",
  },
];

const PAPER_ROWS = [
  ["Neura Robotics", "Humanoid and cognitive robots; Neuraverse software platform", "Not stated (unverified)"],
  ["Universal Robots", "Collaborative industrial robot arms (cobots)", "Not stated (unverified)"],
  ["X Square Robot", "Wheeled bimanual research robots", "Not stated (unverified)"],
  ["Mantis Robotics", "Industrial arms with onboard physical sensing", "Not stated (unverified)"],
  ["PickNik Robotics", "Motion planning and robot manipulation software", "Not stated (unverified)"],
];

const TRUST_ROWS = [
  {
    label: "Approval before writes",
    body: "External actions such as opening a GitHub issue or uploading a report pause the task. Approval is bound to the exact arguments; change them and Orbit asks again.",
  },
  {
    label: "Keys stay in the gateway",
    body: "Connected tools run through Fly.io Sprites Connector gateways. Orbit sends the request without a credential and never stores the provider key.",
  },
  {
    label: "Memory with an exit",
    body: "Only approved preferences, project facts and task outcomes are kept. Every memory can be inspected, searched and deleted from the dashboard.",
  },
  {
    label: "Bounded by design",
    body: "Plans cap at 12 steps and 15 minutes. Retries are bounded, tool calls time out, and model token and cost budgets can be configured per task.",
  },
];

function TrackRow({
  item,
  delay,
}: {
  item: { time: string; title: string; detail: string };
  delay: number;
}) {
  return (
    <li
      className="hero-track-item relative pl-7"
      style={{ animationDelay: `${delay}ms` }}
    >
      <span className="absolute -left-[4.5px] top-[7px] h-[9px] w-[9px] rounded-full border border-accent-300/60 bg-ink-900" />
      <div className="flex items-baseline justify-between gap-3">
        <span className="text-[13px] font-medium text-bone-100">{item.title}</span>
        <span className="font-mono text-[10px] text-bone-600">{item.time}</span>
      </div>
      <p className="mt-0.5 max-w-[38ch] text-[11.5px] leading-relaxed text-bone-500">
        {item.detail}
      </p>
    </li>
  );
}

export default function LandingPage() {
  return (
    <div className="landing-shell relative min-h-screen overflow-hidden">
      {/* Navigation */}
      <header className="sticky top-0 z-40 border-b border-white/[0.06] bg-ink-950/75 backdrop-blur-md">
        <div className="mx-auto flex h-16 w-full max-w-[1400px] items-center justify-between px-5 sm:px-8 lg:px-10">
          <OrbitLogo href="/" />
          <nav className="hidden items-center gap-8 text-[13px] text-bone-400 md:flex">
            <a href="#how" className="transition hover:text-bone-50">
              How it works
            </a>
            <a href="#deliverable" className="transition hover:text-bone-50">
              Deliverables
            </a>
            <a href="#trust" className="transition hover:text-bone-50">
              Trust
            </a>
          </nav>
          <div className="flex items-center gap-2.5">
            <Link
              href="/login"
              className="focus-ring rounded-lg px-3 py-2 text-[13px] font-medium text-bone-300 transition hover:text-white"
            >
              Sign in
            </Link>
            <Link
              href="/register"
              className="focus-ring inline-flex h-9 items-center rounded-[10px] border border-white/70 bg-bone-50 px-4 text-[13px] font-medium text-ink-950 transition hover:bg-white"
            >
              Start a goal
            </Link>
          </div>
        </div>
      </header>

      <main className="relative mx-auto w-full max-w-[1400px] px-5 sm:px-8 lg:px-10">
        {/* Hero */}
        <section className="relative grid items-center gap-14 pb-20 pt-12 lg:grid-cols-[1.04fr_0.96fr] lg:gap-10 lg:pb-28 lg:pt-16">
          <div className="relative z-10 max-w-[680px]">
            <p className="hero-track-item inline-flex items-center gap-2 text-[13px] font-medium text-bone-400" style={{ animationDelay: "60ms" }}>
              <span className="relative flex h-2 w-2">
                <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-accent-400 opacity-40" />
                <span className="relative inline-flex h-2 w-2 rounded-full bg-accent-400" />
              </span>
              Personal operating agent · live on Fly.io
            </p>
            <h1 className="mt-6 font-display text-[clamp(3.65rem,7vw,6.5rem)] font-normal leading-[0.86] tracking-[-0.015em] text-bone-50">
              <span className="hero-track-item block" style={{ animationDelay: "120ms" }}>
                Close the tab.
              </span>
              <span
                className="hero-track-item block italic text-bone-100"
                style={{ animationDelay: "220ms" }}
              >
                Orbit keeps going.
              </span>
            </h1>
            <p
              className="hero-track-item mt-7 max-w-[33rem] text-[16px] leading-[1.75] text-bone-300 sm:text-[17px]"
              style={{ animationDelay: "340ms" }}
            >
              Give Orbit a goal. It plans the work, runs real tools on a persistent
              cloud computer, pauses for your approval on external actions, and
              leaves the deliverable on disk — even if you are no longer there.
            </p>
            <div
              className="hero-track-item mt-9 flex flex-wrap items-center gap-3"
              style={{ animationDelay: "440ms" }}
            >
              <Link
                href="/register"
                className="focus-ring inline-flex h-12 items-center rounded-[11px] border border-white/70 bg-bone-50 px-6 text-[14px] font-medium text-ink-950 transition hover:bg-white"
              >
                Create your workspace
              </Link>
              <Link
                href="/login"
                className="focus-ring inline-flex h-12 items-center rounded-[11px] border border-white/[0.14] px-5 text-[14px] font-medium text-bone-100 transition hover:border-white/25 hover:bg-white/[0.04]"
              >
                Sign in
              </Link>
            </div>
            <p
              className="hero-track-item mt-5 text-[12px] text-bone-500"
              style={{ animationDelay: "520ms" }}
            >
              No credit card. Your workspace runs at{" "}
              <span className="font-mono text-[11px] text-bone-400">
                orbit-personal-agent.fly.dev
              </span>
              .
            </p>
          </div>

          {/* The uninterrupted run */}
          <div className="relative mx-auto w-full max-w-[560px] lg:max-w-none">
            <svg
              viewBox="0 0 900 760"
              fill="none"
              aria-hidden="true"
              className="pointer-events-none absolute -right-40 -top-28 h-auto w-[780px] max-w-none opacity-80 lg:-right-56 lg:w-[880px]"
            >
              <ellipse
                cx="450"
                cy="380"
                rx="390"
                ry="168"
                transform="rotate(-26 450 380)"
                stroke="rgba(154,134,255,0.28)"
                strokeWidth="1.1"
                className="orbit-draw"
              />
              <ellipse
                cx="450"
                cy="380"
                rx="300"
                ry="120"
                transform="rotate(-26 450 380)"
                stroke="rgba(239,234,224,0.1)"
                strokeWidth="1"
                className="orbit-draw-late"
              />
              <circle cx="742" cy="188" r="5" fill="#B9ABFF" />
              <circle cx="720" cy="206" r="2" fill="rgba(239,234,224,0.55)" />
            </svg>

            <div className="relative">
              <div className="mb-6 flex items-end justify-between gap-4 border-b border-white/10 pb-3">
                <p className="font-display text-[27px] leading-[1.05] text-bone-100 sm:text-[30px]">
                  One closed tab. One finished run.
                </p>
                <span className="hidden shrink-0 font-mono text-[10px] text-bone-600 sm:block">
                  specimen 01
                </span>
              </div>

              <ol className="relative ml-[4px] space-y-4 border-l border-white/[0.11]">
                {TRACK_BEFORE.map((item, index) => (
                  <TrackRow key={item.title} item={item} delay={520 + index * 110} />
                ))}

                {/* Browser closure marker */}
                <li
                  className="hero-track-item relative -ml-[5px] py-1.5 pl-0"
                  style={{ animationDelay: "880ms" }}
                >
                  <div className="flex items-center gap-3">
                    <span className="relative z-10 flex h-[11px] w-[11px] shrink-0 items-center justify-center rounded-full border border-bone-300/60 bg-ink-950">
                      <span className="h-[3px] w-[3px] rounded-full bg-bone-200" />
                    </span>
                    <span className="h-px flex-1 border-t border-dashed border-white/20" />
                    <span className="font-display text-[21px] italic leading-none text-accent-200">
                      You close the browser here
                    </span>
                    <span className="hidden h-px w-10 border-t border-dashed border-white/20 sm:block" />
                  </div>
                </li>

                <div className="relative">
                  <span
                    className="orbit-draw-late absolute -left-[4.5px] -top-1 h-[calc(100%+2.25rem)] w-[2px] rounded-full bg-gradient-to-b from-accent-300/80 via-accent-400/40 to-accent-400/0"
                    aria-hidden="true"
                  />
                  <div className="space-y-4">
                    {TRACK_AFTER.map((item, index) => (
                      <TrackRow
                        key={item.title}
                        item={item}
                        delay={1000 + index * 110}
                      />
                    ))}
                  </div>
                </div>
              </ol>

              {/* The paper deliverable */}
              <article
                className="hero-track-item landing-paper relative z-10 ml-auto mt-9 max-w-[410px] -rotate-[1.4deg] rounded-[3px] p-5 shadow-paper sm:p-6"
                style={{ animationDelay: "1380ms" }}
              >
                <div className="flex items-center justify-between gap-3 border-b border-[#1c1b18]/15 pb-3 font-mono text-[9.5px] uppercase tracking-[0.08em] text-[#5a564d]">
                  <span>Deliverable · Markdown</span>
                  <span>saved to disk</span>
                </div>
                <h3 className="mt-3 font-display text-[33px] leading-[0.98] text-[#1c1b18]">
                  Robotics Company Comparison
                </h3>
                <p className="mt-2 text-[11.5px] leading-[1.55] text-[#3d3a33]">
                  Five robotics companies researched from public sources. Product
                  focus compared; pricing absent from the sources labeled unverified.
                </p>
                <div className="mt-3 space-y-1.5 border-t border-[#1c1b18]/12 pt-3 text-[10.5px] text-[#34322c]">
                  {PAPER_ROWS.slice(0, 3).map(([name, focus], i) => (
                    <div key={name} className="flex gap-2">
                      <span className="w-3 shrink-0 font-mono text-[9px] text-[#706b60]">
                        {i + 1}
                      </span>
                      <span className="min-w-0 flex-1 truncate">
                        <span className="font-medium text-[#1c1b18]">{name}</span>
                        {" — "}
                        {focus}
                      </span>
                      <span className="shrink-0 font-mono text-[9px]">[{i + 1}]</span>
                    </div>
                  ))}
                </div>
                <div className="mt-3 flex items-center justify-between gap-2 border-t border-[#1c1b18]/12 pt-3">
                  <span className="text-[10px] text-[#4e4b43]">
                    Sources 1–5 · timestamps preserved
                  </span>
                  <span className="rounded-[3px] border border-[#2a2822]/40 px-1.5 py-0.5 font-mono text-[8.5px] uppercase tracking-[0.08em] text-[#2a2822]">
                    pricing unverified
                  </span>
                </div>
              </article>
            </div>
          </div>
        </section>

        {/* Plain claims strip */}
        <section className="grid gap-6 border-t border-white/10 py-8 sm:grid-cols-3 sm:gap-10">
          {[
            ["Bounded plans", "Every run is capped in steps, tool time, attempts and model spend."],
            ["Real tools", "Web research, durable files, schedules and connector calls — not simulated output."],
            ["Receipts included", "Each step, tool call and approval is persisted as an inspectable event."],
          ].map(([title, body]) => (
            <div key={title} className="sm:border-l sm:border-white/10 sm:pl-5 sm:first:border-l-0 sm:first:pl-0">
              <h2 className="text-[13px] font-semibold text-bone-100">{title}</h2>
              <p className="mt-1.5 max-w-[34ch] text-[12.5px] leading-relaxed text-bone-500">
                {body}
              </p>
            </div>
          ))}
        </section>

        {/* How it works */}
        <section id="how" className="border-t border-white/10 py-20 lg:py-28">
          <div className="grid gap-12 lg:grid-cols-[0.86fr_1.14fr] lg:gap-20">
            <div>
              <h2 className="font-display text-[clamp(2.9rem,5.2vw,4.7rem)] font-normal leading-[0.93] tracking-[-0.01em] text-bone-50">
                From a sentence
                <br />
                <span className="italic text-bone-300">to finished work.</span>
              </h2>
              <p className="mt-6 max-w-[30rem] text-[14.5px] leading-[1.75] text-bone-400">
                Orbit is not a chat window with a to-do list attached. It is a runtime
                that holds the plan, the state and the memory — while the dashboard
                stays a place to look in.
              </p>
            </div>
            <ol className="border-t border-white/10">
              {STEPS.map((step) => (
                <li
                  key={step.n}
                  className="grid grid-cols-[52px_1fr] gap-4 border-b border-white/10 py-7 first:pt-6 sm:grid-cols-[72px_1fr]"
                >
                  <span className="font-display text-[2.1rem] italic leading-none text-accent-300/90">
                    {step.n}
                  </span>
                  <div>
                    <h3 className="text-[17px] font-medium tracking-[-0.01em] text-bone-50">
                      {step.title}
                    </h3>
                    <p className="mt-2 max-w-[52ch] text-[13.5px] leading-[1.75] text-bone-400">
                      {step.body}
                    </p>
                  </div>
                </li>
              ))}
            </ol>
          </div>
        </section>

        {/* Deliverable showcase */}
        <section id="deliverable" className="border-t border-white/10 py-20 lg:py-28">
          <div className="grid items-center gap-14 lg:grid-cols-[1.06fr_0.94fr] lg:gap-20">
            <div className="relative">
              <div
                className="absolute -inset-8 -z-10 rounded-full bg-accent-500/[0.055] blur-3xl"
                aria-hidden="true"
              />
              <article className="landing-paper relative mx-auto max-w-[610px] -rotate-[0.8deg] rounded-[3px] p-7 shadow-paper sm:p-10">
                <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#1c1b18]/15 pb-4 font-mono text-[10px] uppercase tracking-[0.08em] text-[#5a564d]">
                  <span>Sample deliverable · from a real Orbit run</span>
                  <span>Markdown · 9.9 KB</span>
                </div>
                <h3 className="mt-6 font-display text-[clamp(2.6rem,5vw,3.6rem)] leading-[0.92] text-[#1c1b18]">
                  Robotics Company
                  <br />
                  Comparison
                </h3>
                <p className="mt-4 max-w-[50ch] text-[13px] leading-[1.7] text-[#3c3932]">
                  Five robotics companies researched from public sources; product
                  focus extracted from source text. Public pricing absent from the
                  retrieved pages is labeled unverified, never estimated.
                </p>

                <div className="mt-7 border-t border-[#1c1b18]/15 pt-5">
                  <h4 className="font-display text-[24px] leading-none text-[#1c1b18]">
                    Executive summary
                  </h4>
                  <ul className="mt-3.5 space-y-2 text-[12px] leading-[1.6] text-[#34322c]">
                    <li className="flex gap-2.5">
                      <span className="font-mono text-[9px] text-[#777163]">[1]</span>
                      <span>
                        <strong className="font-semibold text-[#1c1b18]">Neura Robotics</strong> — German
                        robotics company developing cognitive robots and the Neuraverse
                        software ecosystem.
                      </span>
                    </li>
                    <li className="flex gap-2.5">
                      <span className="font-mono text-[9px] text-[#777163]">[2]</span>
                      <span>
                        <strong className="font-semibold text-[#1c1b18]">Universal Robots</strong> — global
                        manufacturer of collaborative industrial robot arms (cobots).
                      </span>
                    </li>
                    <li className="flex gap-2.5">
                      <span className="font-mono text-[9px] text-[#777163]">[3]</span>
                      <span>
                        <strong className="font-semibold text-[#1c1b18]">X Square Robot</strong> — builds
                        wheeled, bimanual research robots including the QUANTA X1 Pro
                        and QUANTA X2.
                      </span>
                    </li>
                  </ul>
                  <div className="mt-4 border-l-2 border-[#1c1b18]/45 bg-[#1c1b18]/[0.045] px-3 py-2 text-[11.5px] leading-relaxed text-[#34322c]">
                    <strong className="font-semibold text-[#1c1b18]">Pricing:</strong> no
                    public pricing figures were found in the retrieved sources, so
                    pricing is marked <em>not verified / not publicly stated</em>.
                  </div>
                </div>

                <div className="mt-7 border-t border-[#1c1b18]/15 pt-4">
                  <table className="w-full border-collapse text-left text-[10.5px] text-[#34322c]">
                    <thead>
                      <tr className="text-[9.5px] uppercase tracking-[0.07em] text-[#6f6a5e]">
                        <th className="border-b border-[#1c1b18]/20 pb-2 font-medium">Company</th>
                        <th className="border-b border-[#1c1b18]/20 pb-2 font-medium">Focus</th>
                        <th className="border-b border-[#1c1b18]/20 pb-2 text-right font-medium">
                          Public pricing
                        </th>
                      </tr>
                    </thead>
                    <tbody>
                      {PAPER_ROWS.slice(0, 3).map(([company, focus, pricing]) => (
                        <tr key={company}>
                          <td className="border-b border-[#1c1b18]/10 py-2 pr-3 font-medium text-[#1c1b18]">
                            {company}
                          </td>
                          <td className="border-b border-[#1c1b18]/10 py-2 pr-3">{focus}</td>
                          <td className="whitespace-nowrap border-b border-[#1c1b18]/10 py-2 text-right font-mono text-[9.5px] text-[#5a564d]">
                            {pricing}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  <p className="mt-3 font-mono text-[9px] leading-relaxed text-[#777163]">
                    Sources 1–5 · en.wikipedia.org · retrieved 2026-12-22T01:45:26Z
                  </p>
                </div>
              </article>
            </div>

            <div>
              <h2 className="font-display text-[clamp(2.9rem,5.2vw,4.7rem)] font-normal leading-[0.93] tracking-[-0.01em] text-bone-50">
                A deliverable,
                <br />
                <span className="italic text-bone-300">not a transcript.</span>
              </h2>
              <p className="mt-6 max-w-[32rem] text-[14.5px] leading-[1.75] text-bone-400">
                When a run ends, you get a file with its reasoning attached. The
                report above came from an actual Orbit task — no retouching, no
                invented prices.
              </p>
              <div className="mt-9 space-y-6 border-t border-white/10 pt-7">
                {[
                  [
                    "Sources stay attached",
                    "Every claim carries a numbered citation, source URL, domain and retrieval timestamp.",
                  ],
                  [
                    "Missing data stays missing",
                    "If pricing is not in the source, Orbit says so on the page instead of filling the gap.",
                  ],
                  [
                    "The file outlives the session",
                    "Markdown lands in durable storage. Download it today; it is still there after a restart.",
                  ],
                ].map(([title, body]) => (
                  <div key={title} className="grid grid-cols-[14px_1fr] gap-3">
                    <span className="mt-[9px] h-[5px] w-[5px] rounded-full bg-accent-300" />
                    <div>
                      <h3 className="text-[14px] font-medium text-bone-100">{title}</h3>
                      <p className="mt-1 max-w-[42ch] text-[13px] leading-[1.7] text-bone-500">
                        {body}
                      </p>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </section>

        {/* Trust */}
        <section id="trust" className="border-t border-white/10 py-20 lg:py-28">
          <div className="grid gap-12 lg:grid-cols-[0.86fr_1.14fr] lg:gap-20">
            <div>
              <h2 className="font-display text-[clamp(2.9rem,5.2vw,4.7rem)] font-normal leading-[0.93] tracking-[-0.01em] text-bone-50">
                It can act.
                <br />
                <span className="italic text-bone-300">It asks first.</span>
              </h2>
              <p className="mt-6 max-w-[30rem] text-[14.5px] leading-[1.75] text-bone-400">
                Autonomy is useful only when it is bounded. Orbit keeps sensitive
                actions under your control and keeps service credentials outside
                the agent entirely.
              </p>
            </div>
            <div className="border-t border-white/10">
              {TRUST_ROWS.map((row) => (
                <div
                  key={row.label}
                  className="grid gap-2 border-b border-white/10 py-6 sm:grid-cols-[180px_1fr] sm:gap-8"
                >
                  <h3 className="text-[13.5px] font-medium text-bone-100">{row.label}</h3>
                  <p className="max-w-[52ch] text-[13px] leading-[1.75] text-bone-400">
                    {row.body}
                  </p>
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* Closing CTA */}
        <section className="pb-20 pt-4 lg:pb-28">
          <div className="relative overflow-hidden rounded-[24px] border border-white/[0.09] bg-ink-900/85 px-6 py-16 text-center sm:px-12 sm:py-20">
            <svg
              viewBox="0 0 1000 400"
              fill="none"
              aria-hidden="true"
              className="pointer-events-none absolute left-1/2 top-1/2 h-auto w-[1100px] max-w-none -translate-x-1/2 -translate-y-1/2 opacity-70"
            >
              <ellipse
                cx="500"
                cy="200"
                rx="470"
                ry="150"
                transform="rotate(-12 500 200)"
                stroke="rgba(154,134,255,0.2)"
                strokeWidth="1.1"
              />
              <ellipse
                cx="500"
                cy="200"
                rx="360"
                ry="110"
                transform="rotate(9 500 200)"
                stroke="rgba(239,234,224,0.08)"
                strokeWidth="1"
              />
              <circle cx="86" cy="108" r="4.5" fill="#B9ABFF" />
            </svg>
            <div className="relative">
              <p className="font-mono text-[11px] text-accent-300">ready when you are</p>
              <h2 className="mx-auto mt-4 max-w-[20ch] font-display text-[clamp(2.9rem,6.2vw,5.5rem)] font-normal leading-[0.9] tracking-[-0.01em] text-bone-50">
                Your work doesn&apos;t stop{" "}
                <span className="italic text-bone-200">when you close the tab.</span>
              </h2>
              <div className="mt-8 flex flex-wrap items-center justify-center gap-3">
                <Link
                  href="/register"
                  className="focus-ring inline-flex h-12 items-center rounded-[11px] border border-white/70 bg-bone-50 px-6 text-[14px] font-medium text-ink-950 transition hover:bg-white"
                >
                  Create your workspace
                </Link>
                <Link
                  href="/login"
                  className="focus-ring inline-flex h-12 items-center rounded-[11px] border border-white/[0.14] px-5 text-[14px] font-medium text-bone-100 transition hover:border-white/25 hover:bg-white/[0.04]"
                >
                  Sign in
                </Link>
              </div>
            </div>
          </div>
        </section>
      </main>

      <footer className="border-t border-white/[0.07]">
        <div className="mx-auto flex w-full max-w-[1400px] flex-col gap-3 px-5 py-7 text-[12px] text-bone-500 sm:flex-row sm:items-center sm:justify-between sm:px-8 lg:px-10">
          <div className="flex items-center gap-3">
            <OrbitLogo href="/" compact />
            <span>Built for Fly.io Hack-mas 2026. Live on Fly.io.</span>
          </div>
          <div className="flex items-center gap-5">
            <a href="#how" className="transition hover:text-bone-200">
              How it works
            </a>
            <a href="#trust" className="transition hover:text-bone-200">
              Trust
            </a>
            <Link href="/login" className="transition hover:text-bone-200">
              Sign in
            </Link>
          </div>
        </div>
      </footer>
    </div>
  );
}
