import Link from "next/link";
import { OrbitLogo } from "@/components/layout/Logo";

const LEDGER_BEFORE = [
  ["18:02:11", "task.created", "goal received"],
  ["18:02:11", "memory.search", "2 records retrieved"],
  ["18:02:11", "task.plan.created", "6 bounded steps"],
  ["18:02:14", "research.search", "5 sources found"],
  ["18:02:16", "research.fetch", "5 pages extracted"],
];

const LEDGER_AFTER = [
  ["18:04:02", "artifact.generate", "report.md / 9.9 KB saved"],
  ["18:04:03", "connector.status", "gateway unavailable (reported)"],
  ["18:04:03", "schedule.create", "next run 2026-12-23 09:00Z"],
  ["18:04:04", "task.completed", "state + events persisted"],
];

const CONTROL_ITEMS = [
  ["Step limit", "12 per task"],
  ["Writes", "approval first"],
  ["Storage", "SQLite + disk"],
  ["Connector keys", "stay in gateway"],
];

const STEPS = [
  {
    n: "01",
    title: "State the outcome",
    body: "Write the goal like a brief to a capable operator. Attach a project when there is context worth carrying forward into later runs.",
  },
  {
    n: "02",
    title: "Orbit plans and runs",
    body: "It retrieves relevant memory, validates a structured plan against the tool registry, and executes one bounded step at a time with real tools.",
  },
  {
    n: "03",
    title: "You return to the file",
    body: "External writes wait for your approval on the exact action. Everything else finishes, persists, and leaves a deliverable you can open or download.",
  },
];

const PAPER_ROWS = [
  ["Neura Robotics", "Humanoid + cognitive robots; Neuraverse platform"],
  ["Universal Robots", "Collaborative industrial robot arms (cobots)"],
  ["X Square Robot", "Wheeled bimanual research robots"],
];

const GUARANTEES = [
  {
    label: "Approval before writes",
    body: "Opening an issue or uploading a file pauses the task. Approval is bound to a SHA-256 hash of the exact resolved arguments — change them and Orbit asks again.",
  },
  {
    label: "Keys stay in the gateway",
    body: "Connected tools go through Fly.io Sprites Connector gateways. Orbit sends the request without a credential and never stores the provider key.",
  },
  {
    label: "Memory you can inspect",
    body: "Only approved preferences, project facts and concise task outcomes are kept. Each memory shows its source task and can be deleted.",
  },
  {
    label: "Limits are enforced",
    body: "12 steps, 15 minutes, bounded retries, per-tool timeouts, token and cost caps. Destructive tools are disabled by default.",
  },
];

function LedgerRow({ row, hot = false }: { row: string[]; hot?: boolean }) {
  const [time, event, detail] = row;
  return (
    <div className="grid grid-cols-[48px_1fr] gap-x-2 gap-y-0.5 border-b border-white/[0.07] px-3 py-2 last:border-b-0 sm:grid-cols-[54px_118px_1fr] sm:gap-x-3">
      <span className="font-mono text-[10px] text-bone-600">{time}</span>
      <span className={`font-mono text-[10.5px] ${hot ? "text-signal-400" : "text-bone-500"}`}>
        {event}
      </span>
      <span className="col-start-2 text-[11.5px] text-bone-100 sm:col-start-3">
        {detail}
      </span>
    </div>
  );
}

export default function LandingPage() {
  return (
    <div className="manual-shell min-h-screen">
      {/* Utility strip */}
      <div className="border-b border-ink bg-ink px-4 py-2 text-bone-100 sm:px-8">
        <div className="mx-auto flex max-w-[1440px] items-center justify-between gap-4 font-mono text-[10px] uppercase tracking-[0.06em]">
          <span>Orbit / Personal operating agent</span>
          <span className="flex items-center gap-2">
            <span className="inline-block h-2 w-2 animate-blink bg-signal-500" />
            Runtime online
            <span className="hidden text-bone-500 sm:inline">/ fra · fly.io machine</span>
          </span>
        </div>
      </div>

      {/* Header */}
      <header className="border-b-2 border-ink bg-bone-100">
        <div className="mx-auto flex h-16 max-w-[1440px] items-center justify-between px-4 sm:px-8">
          <OrbitLogo href="/" />
          <nav className="hidden items-center gap-7 text-[13px] font-semibold md:flex">
            <a href="#how" className="hover:underline hover:decoration-2 hover:underline-offset-4">
              How it works
            </a>
            <a
              href="#deliverable"
              className="hover:underline hover:decoration-2 hover:underline-offset-4"
            >
              Deliverable
            </a>
            <a
              href="#guarantees"
              className="hover:underline hover:decoration-2 hover:underline-offset-4"
            >
              Guarantees
            </a>
          </nav>
          <div className="flex items-center gap-3">
            <Link
              href="/login"
              className="hidden px-2 text-[13px] font-semibold underline-offset-4 hover:underline sm:inline"
            >
              Sign in
            </Link>
            <Link
              href="/register"
              className="manual-button h-10 border-ink bg-ink px-4 text-bone-50 hover:border-accent-600 hover:bg-accent-600"
            >
              Open Orbit
            </Link>
          </div>
        </div>
      </header>

      <main>
        {/* Hero */}
        <section className="border-b-2 border-ink">
          <div className="mx-auto grid max-w-[1440px] lg:grid-cols-[1.04fr_0.96fr]">
            <div className="flex flex-col justify-between px-4 py-10 sm:px-8 lg:px-10 lg:py-14">
              <div>
                <div className="inline-flex items-center gap-2 border-2 border-ink px-2.5 py-1.5 font-mono text-[10px] uppercase tracking-[0.04em]">
                  <span className="h-2 w-2 bg-signal-500" />
                  Personal operating agent · live on Fly.io
                </div>
                <h1 className="type-wide mt-8 text-[clamp(3.4rem,6.8vw,6.2rem)] uppercase text-ink">
                  Close it.
                  <br />
                  It keeps
                  <br />
                  running.
                </h1>
                <p className="mt-7 max-w-[37rem] text-[16px] leading-[1.65] text-ink/80">
                  Orbit is a personal operating agent running on a Fly.io Machine. Give it a
                  goal: it plans bounded steps, runs real tools, waits for your approval before
                  external writes, and saves the deliverable on durable disk — whether or not
                  your browser is still open.
                </p>
                <div className="mt-8 flex flex-wrap items-center gap-3">
                  <Link
                    href="/register"
                    className="manual-button border-ink bg-ink text-bone-50 hover:border-accent-600 hover:bg-accent-600"
                  >
                    Give Orbit a goal
                  </Link>
                  <Link
                    href="/login"
                    className="manual-button border-ink text-ink hover:bg-ink hover:text-bone-50"
                  >
                    Sign in
                  </Link>
                </div>
                <p className="mt-4 font-mono text-[10px] uppercase tracking-[0.05em] text-ink/55">
                  No card required / live at orbit-personal-agent.fly.dev
                </p>
              </div>

              <div className="mt-12 grid grid-cols-2 border-2 border-ink sm:grid-cols-4">
                {CONTROL_ITEMS.map(([label, value]) => (
                  <div
                    key={label}
                    className="border-b-2 border-r-2 border-ink bg-bone-100 p-3 last:border-r-2 sm:border-b-0 [&:nth-child(2n)]:border-r-0 sm:[&:nth-child(2n)]:border-r-2 sm:last:border-r-0"
                  >
                    <div className="font-mono text-[9.5px] uppercase tracking-[0.05em] text-ink/55">
                      {label}
                    </div>
                    <div className="mt-1 text-[13px] font-bold">{value}</div>
                  </div>
                ))}
              </div>
            </div>

            {/* Cobalt execution panel */}
            <div className="flex flex-col border-t-2 border-ink bg-accent-600 px-4 py-8 text-bone-50 sm:px-8 lg:border-l-2 lg:border-t-0 lg:px-9 lg:py-10">
              <div className="flex items-center justify-between gap-4 border-b border-bone-50/40 pb-3 font-mono text-[10px] uppercase tracking-[0.06em]">
                <span>Recorded run / specimen 01</span>
                <span className="text-bone-50/70">2026-12-22 / 18:02 UTC</span>
              </div>
              <h2 className="type-wide mt-6 text-[clamp(1.9rem,3.1vw,2.6rem)] uppercase text-bone-50">
                A tab closes.
                <br />
                The runtime keeps working.
              </h2>

              <div className="mt-6 border-2 border-ink bg-ink text-bone-100">
                <div className="flex items-center justify-between gap-3 border-b border-white/15 px-3 py-2 font-mono text-[10px] text-bone-500">
                  <span>ORBIT RUNTIME / tsk_a6e98825</span>
                  <span>FRA / 6 STEPS</span>
                </div>
                <div className="status-ledger">
                  {LEDGER_BEFORE.map((row) => (
                    <LedgerRow key={row[1]} row={row} />
                  ))}
                  <div className="flex items-center justify-between gap-2 bg-signal-500 px-3 py-2 font-mono text-[10.5px] font-bold uppercase tracking-[0.04em] text-ink">
                    <span>18:03:02 — tab closed</span>
                    <span>runtime continued</span>
                  </div>
                  {LEDGER_AFTER.map((row) => (
                    <LedgerRow key={row[1]} row={row} hot />
                  ))}
                </div>
                <div className="flex items-center justify-between gap-3 border-t border-white/15 px-3 py-2 font-mono text-[10px] uppercase tracking-[0.04em]">
                  <span className="text-bone-500">Deliverable / report.md</span>
                  <span className="border border-signal-500 px-1.5 py-0.5 text-signal-400">
                    9.9 KB saved
                  </span>
                </div>
              </div>

              <div className="mt-6 grid grid-cols-3 border-t border-bone-50/40 pt-4">
                {[
                  ["05", "sources read"],
                  ["06", "steps run"],
                  ["00", "prices guessed"],
                ].map(([n, label]) => (
                  <div key={label}>
                    <div className="type-wide text-[2rem] text-bone-50">{n}</div>
                    <div className="mt-1 font-mono text-[9.5px] uppercase tracking-[0.05em] text-bone-50/70">
                      {label}
                    </div>
                  </div>
                ))}
              </div>
              <p className="mt-4 font-mono text-[10px] leading-relaxed text-bone-50/70">
                Every step start, tool call and result is persisted before the next step begins.
              </p>
            </div>
          </div>
        </section>

        {/* Manifesto strip */}
        <div className="border-b-2 border-ink bg-ink px-4 py-4 text-bone-100 sm:px-8">
          <div className="mx-auto flex max-w-[1440px] flex-wrap gap-x-8 gap-y-2 font-mono text-[10px] uppercase tracking-[0.06em]">
            {[
              "Independent of the browser",
              "Approval-gated external writes",
              "SQLite + artifacts on durable disk",
              "Real Sprites connector gateway calls",
            ].map((item) => (
              <span key={item} className="flex items-center gap-2">
                <span className="inline-block h-1.5 w-1.5 bg-signal-500" />
                {item}
              </span>
            ))}
          </div>
        </div>

        {/* How it works */}
        <section id="how" className="border-b-2 border-ink">
          <div className="mx-auto max-w-[1440px] px-4 sm:px-8">
            <div className="grid gap-8 py-14 lg:grid-cols-[1.15fr_0.85fr] lg:items-end lg:py-20">
              <h2 className="type-wide text-[clamp(2.6rem,5.2vw,4.8rem)] uppercase text-ink">
                A goal goes in.
                <br />
                A finished file
                <br />
                comes out.
              </h2>
              <p className="max-w-[34rem] text-[15px] leading-[1.7] text-ink/75 lg:justify-self-end">
                Orbit is not a chat window with a to-do list attached. It is a runtime that holds
                the plan, the state and the memory while the dashboard stays a place to look in.
              </p>
            </div>

            <div className="grid border-t-2 border-ink md:grid-cols-3">
              {STEPS.map((step, index) => (
                <div
                  key={step.n}
                  className={`border-b-2 border-ink py-9 md:border-b-0 md:px-7 ${
                    index === 0 ? "md:pl-0" : ""
                  } ${index < STEPS.length - 1 ? "md:border-r-2" : "md:pr-0"}`}
                >
                  <div className="type-wide text-[4.6rem] leading-none text-accent-600">
                    {step.n}
                  </div>
                  <h3 className="mt-5 text-[21px] font-bold tracking-[-0.02em]">{step.title}</h3>
                  <p className="mt-2.5 max-w-[36ch] text-[14px] leading-[1.7] text-ink/75">
                    {step.body}
                  </p>
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* Deliverable */}
        <section id="deliverable" className="border-b-2 border-ink bg-ink text-bone-100">
          <div className="mx-auto grid max-w-[1440px] grid-cols-1 gap-12 px-4 py-16 sm:px-8 lg:grid-cols-[0.86fr_1.14fr] lg:items-center lg:py-24">
            <div className="min-w-0">
              <div className="mb-5 inline-flex items-center gap-2 border border-bone-100/30 px-2.5 py-1 font-mono text-[10px] uppercase tracking-[0.05em] text-bone-300">
                <span className="h-1.5 w-1.5 bg-signal-500" />
                Deliverables
              </div>
              <h2 className="type-wide text-[clamp(2.6rem,5.1vw,4.6rem)] uppercase text-bone-50">
                A deliverable.
                <br />
                Not a
                <br />
                transcript.
              </h2>
              <p className="mt-6 max-w-[33rem] text-[15px] leading-[1.7] text-bone-400">
                When a run ends you get a file with its receipts attached. The report on the
                right came from an actual Orbit task — no retouching, no invented prices.
              </p>
              <div className="mt-9 border-t border-white/15">
                {[
                  [
                    "Sources stay attached",
                    "Numbered citations, source URLs, domains and retrieval timestamps on every claim.",
                  ],
                  [
                    "Missing data stays missing",
                    "If pricing is not in the source, the report says so instead of filling the gap.",
                  ],
                  [
                    "The file outlives the session",
                    "Markdown on durable storage. Download it today; it is still there after a restart.",
                  ],
                ].map(([title, body]) => (
                  <div key={title} className="border-b border-white/15 py-4">
                    <div className="flex items-start gap-3">
                      <span className="mt-1.5 inline-block h-2 w-2 shrink-0 bg-signal-500" />
                      <div>
                        <h3 className="text-[14px] font-bold text-bone-100">{title}</h3>
                        <p className="mt-1 max-w-[40ch] text-[13px] leading-relaxed text-bone-400">
                          {body}
                        </p>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </div>

            <article className="hard-document min-w-0 max-w-full border-2 border-bone-100 p-5 shadow-hard sm:p-9">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b-2 border-ink pb-3 font-mono text-[9.5px] uppercase tracking-[0.05em] text-ink/60">
                <span>Sample deliverable / from a real Orbit run</span>
                <span>Markdown / 9.9 KB</span>
              </div>
              <h3 className="type-wide mt-5 text-[clamp(2.4rem,4.6vw,3.6rem)] uppercase text-ink">
                Robotics Company
                <br />
                Comparison
              </h3>
              <p className="mt-4 max-w-[54ch] text-[13px] leading-[1.65] text-ink/80">
                Five robotics companies researched from public sources. Product focus extracted
                from source text. Public pricing absent from retrieved pages is labeled
                unverified, never estimated.
              </p>

              <div className="mt-6 border-t-2 border-ink pt-4">
                <h4 className="font-wide text-[12px] font-extrabold uppercase tracking-[0.06em]">
                  Executive summary
                </h4>
                <ul className="mt-3 space-y-2 text-[12.5px] leading-[1.6] text-ink/85">
                  {[
                    [
                      "1",
                      "Neura Robotics",
                      "German robotics company developing cognitive robots and the Neuraverse software ecosystem.",
                    ],
                    [
                      "2",
                      "Universal Robots",
                      "Global manufacturer of collaborative industrial robot arms (cobots) based in Odense, Denmark.",
                    ],
                    [
                      "3",
                      "X Square Robot",
                      "Builds wheeled bimanual research robots including the QUANTA X1 Pro and QUANTA X2.",
                    ],
                  ].map(([n, name, body]) => (
                    <li key={n} className="flex gap-2.5">
                      <span className="font-mono text-[10px] text-ink/55">[{n}]</span>
                      <span>
                        <strong className="font-bold text-ink">{name}</strong> — {body}
                      </span>
                    </li>
                  ))}
                </ul>
                <div className="mt-4 border-l-4 border-signal-500 bg-signal-500/[0.12] px-3 py-2.5 text-[12px] leading-relaxed text-ink">
                  <strong className="font-bold uppercase">Pricing:</strong> no public pricing
                  figures were found in the retrieved sources. Marked{" "}
                  <strong className="font-bold">not verified / not publicly stated</strong>.
                </div>
              </div>

              <div className="mt-6 w-full max-w-full overflow-x-auto border-t-2 border-ink pt-4">
                <table className="w-full min-w-[420px] border-collapse text-left">
                  <thead>
                    <tr className="bg-ink font-mono text-[9px] uppercase tracking-[0.05em] text-bone-100">
                      <th className="px-2 py-2 font-medium">Company</th>
                      <th className="px-2 py-2 font-medium">Focus</th>
                      <th className="px-2 py-2 text-right font-medium">Public pricing</th>
                    </tr>
                  </thead>
                  <tbody>
                    {PAPER_ROWS.map(([company, focus]) => (
                      <tr key={company} className="border-b border-ink/25 text-[11px]">
                        <td className="px-2 py-2 font-bold">{company}</td>
                        <td className="px-2 py-2 text-ink/75">{focus}</td>
                        <td className="whitespace-nowrap px-2 py-2 text-right font-mono text-[9.5px] text-ink/60">
                          Not stated (unverified)
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <p className="mt-4 font-mono text-[9px] uppercase leading-relaxed tracking-[0.04em] text-ink/55">
                Sources 1–5 / en.wikipedia.org / retrieved 2026-12-22T01:45:26Z
              </p>
            </article>
          </div>
        </section>

        {/* Guarantees */}
        <section id="guarantees" className="border-b-2 border-ink">
          <div className="mx-auto grid max-w-[1440px] gap-10 px-4 py-14 sm:px-8 lg:grid-cols-[0.82fr_1.18fr] lg:py-24">
            <div>
              <div className="mb-5 inline-flex items-center gap-2 border-2 border-ink px-2.5 py-1 font-mono text-[10px] uppercase tracking-[0.05em]">
                <span className="h-1.5 w-1.5 bg-signal-500" />
                Guarantees
              </div>
              <h2 className="type-wide text-[clamp(2.6rem,5.1vw,4.5rem)] uppercase text-ink">
                It can act.
                <br />
                It asks first.
              </h2>
              <p className="mt-6 max-w-[30rem] text-[15px] leading-[1.7] text-ink/75">
                Autonomy is only useful when it is bounded. Orbit keeps sensitive actions under
                your control and keeps service credentials outside the agent entirely.
              </p>
              <div className="mt-8 border-2 border-ink bg-bone-100 p-4 font-mono text-[10px] uppercase leading-relaxed tracking-[0.04em] text-ink/70">
                Built for Fly.io Hack-mas 2026
                <br />
                Live on Fly.io Machines / Frankfurt (fra)
              </div>
            </div>
            <div className="border-t-2 border-ink">
              {GUARANTEES.map((item, index) => (
                <div
                  key={item.label}
                  className="grid gap-2 border-b border-ink py-5 sm:grid-cols-[52px_190px_1fr] sm:gap-5"
                >
                  <span className="font-mono text-[10px] text-ink/45">
                    {String(index + 1).padStart(2, "0")}
                  </span>
                  <h3 className="text-[14px] font-bold leading-snug">{item.label}</h3>
                  <p className="max-w-[52ch] text-[13.5px] leading-[1.7] text-ink/75">
                    {item.body}
                  </p>
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* Closing CTA */}
        <section className="border-b-2 border-ink bg-accent-600 text-bone-50">
          <div className="mx-auto grid max-w-[1440px] gap-8 px-4 py-16 sm:px-8 lg:grid-cols-[1fr_auto] lg:items-end lg:py-20">
            <div>
              <p className="font-mono text-[10px] uppercase tracking-[0.06em] text-bone-50/70">
                Ready when you are
              </p>
              <h2 className="type-wide mt-4 text-[clamp(3rem,6.8vw,6.2rem)] uppercase text-bone-50">
                Give Orbit
                <br />
                a goal.
              </h2>
              <p className="mt-5 max-w-[34rem] text-[14px] leading-relaxed text-bone-50/80">
                Plans, real tools, approvals, memory and durable files — in one runtime that
                doesn&apos;t stop when you close the tab.
              </p>
            </div>
            <div className="flex flex-wrap gap-3 lg:flex-col lg:items-stretch">
              <Link
                href="/register"
                className="manual-button border-ink bg-signal-500 text-ink hover:bg-signal-400"
              >
                Create workspace
              </Link>
              <Link
                href="/login"
                className="manual-button border-bone-50 bg-transparent text-bone-50 hover:bg-bone-50 hover:text-ink"
              >
                Sign in
              </Link>
            </div>
          </div>
        </section>

        <footer className="bg-ink px-4 py-5 text-bone-500 sm:px-8">
          <div className="mx-auto flex max-w-[1440px] flex-col gap-3 font-mono text-[10px] uppercase tracking-[0.05em] sm:flex-row sm:items-center sm:justify-between">
            <span>Orbit / Built for Fly.io Hack-mas 2026</span>
            <div className="flex items-center gap-5">
              <a href="#how" className="hover:text-bone-100">
                How it works
              </a>
              <a href="#guarantees" className="hover:text-bone-100">
                Guarantees
              </a>
              <Link href="/login" className="hover:text-bone-100">
                Sign in
              </Link>
            </div>
          </div>
        </footer>
      </main>
    </div>
  );
}
