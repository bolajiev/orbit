"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { ArrowUpRight, FolderKanban, ShieldCheck, Sparkles } from "lucide-react";
import { api, errorMessage } from "@/lib/api";
import type { Project } from "@/lib/types";
import { Button } from "@/components/ui/Button";
import { Select, Textarea } from "@/components/ui/Field";
import { ErrorBanner } from "@/components/layout/PageHeader";

const EXAMPLES = [
  "Research five robotics companies, compare their products and publicly available pricing, create a sourced research report, save the report to my connected workspace, and schedule a reminder for tomorrow.",
  "Prepare a project status brief for the Orbit MVP and deliver a Markdown report.",
  "Remind me to review the research report tomorrow at 9am.",
];

export function ObjectiveComposer({
  projects,
  onCreated,
}: {
  projects: Project[];
  onCreated?: () => void;
}) {
  const router = useRouter();
  const [objective, setObjective] = useState("");
  const [projectId, setProjectId] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const textareaRef = useRef<HTMLTextAreaElement | null>(null);

  useEffect(() => {
    if (typeof window !== "undefined" && window.location.hash === "#composer") {
      textareaRef.current?.focus();
    }
  }, []);

  const exampleChips = useMemo(
    () => [
      { label: "Robotics market report", value: EXAMPLES[0] },
      { label: "Project status brief", value: EXAMPLES[1] },
      { label: "Tomorrow's reminder", value: EXAMPLES[2] },
    ],
    [],
  );

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    const trimmed = objective.trim();
    if (trimmed.length < 3) {
      setError("Describe the objective you want Orbit to complete.");
      return;
    }
    setError("");
    setBusy(true);
    try {
      const created = await api.post<{ id: string }>("/api/tasks", {
        objective: trimmed,
        project_id: projectId || null,
        execution_mode: "autonomous",
      });
      setObjective("");
      onCreated?.();
      router.push(`/tasks/${created.id}`);
    } catch (err) {
      setError(errorMessage(err));
      setBusy(false);
    }
  };

  const applyExample = (value: string) => {
    setObjective(value);
    setError("");
    requestAnimationFrame(() => {
      const el = textareaRef.current;
      if (el) {
        el.focus();
        el.setSelectionRange(el.value.length, el.value.length);
      }
    });
  };

  return (
    <section id="composer" className="relative">
      <div className="relative overflow-hidden rounded-2xl border border-accent-400/20 bg-gradient-to-b from-ink-800/95 to-ink-900/95 p-4 shadow-[0_30px_90px_-56px_rgba(124,58,237,0.65)] sm:p-6">
        <div className="pointer-events-none absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-accent-400/50 to-transparent" />
        <div className="mb-4 flex items-start gap-3">
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border border-accent-400/25 bg-accent-500/[0.12] text-accent-300">
            <Sparkles className="h-4 w-4" />
          </div>
          <div>
            <h2 className="text-[15px] font-semibold tracking-tight text-white">Give Orbit a goal</h2>
            <p className="mt-0.5 text-xs leading-relaxed text-zinc-500">
              Orbit plans the work, executes bounded steps with real tools, and reports back — even
              after you close this tab.
            </p>
          </div>
        </div>
        <form onSubmit={submit}>
          {error ? (
            <div className="mb-3">
              <ErrorBanner message={error} onDismiss={() => setError("")} />
            </div>
          ) : null}
          <Textarea
            ref={textareaRef}
            value={objective}
            onChange={(e) => setObjective(e.target.value)}
            rows={3}
            maxLength={2000}
            placeholder="e.g. Research five robotics companies, compare their products and publicly available pricing, create a sourced report, save it to my connected workspace, and schedule a reminder for tomorrow."
            className="min-h-[104px] border-white/[0.08] bg-ink-950/70 px-4 py-3 text-[15px] leading-relaxed placeholder:text-zinc-600 focus:border-accent-400/60"
            onKeyDown={(e) => {
              if ((e.metaKey || e.ctrlKey) && e.key === "Enter") {
                submit(e as unknown as React.FormEvent);
              }
            }}
          />
          <div className="mt-3 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex flex-wrap items-center gap-2">
              <div className="relative">
                <FolderKanban className="pointer-events-none absolute left-2.5 top-1/2 z-10 h-3.5 w-3.5 -translate-y-1/2 text-zinc-500" />
                <Select
                  value={projectId}
                  onChange={(e) => setProjectId(e.target.value)}
                  className="h-8 w-auto max-w-[210px] pl-8 text-xs"
                  aria-label="Project context"
                >
                  <option value="">No project</option>
                  {projects.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.name}
                    </option>
                  ))}
                </Select>
              </div>
              <span
                className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-white/[0.07] bg-white/[0.025] px-2.5 text-[11px] font-medium text-zinc-400"
                title="Orbit runs autonomously; external writes always require explicit approval."
              >
                <ShieldCheck className="h-3.5 w-3.5 text-emerald-400" />
                Autonomous
                <span className="hidden text-zinc-600 md:inline">· approvals on external writes</span>
              </span>
            </div>
            <Button type="submit" variant="primary" size="lg" loading={busy} className="sm:min-w-[132px]">
              {busy ? "Starting…" : "Start task"}
              {!busy ? <ArrowUpRight className="h-4 w-4" /> : null}
            </Button>
          </div>
        </form>
        <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-white/[0.05] pt-3.5">
          <span className="text-[11px] uppercase tracking-[0.1em] text-zinc-600">Examples</span>
          {exampleChips.map((chip) => (
            <button
              key={chip.label}
              type="button"
              onClick={() => applyExample(chip.value)}
              className="rounded-full border border-white/[0.07] bg-white/[0.025] px-2.5 py-1 text-[11px] text-zinc-400 transition hover:border-accent-400/30 hover:bg-accent-500/[0.08] hover:text-accent-200"
            >
              {chip.label}
            </button>
          ))}
          <span className="ml-auto hidden text-[11px] text-zinc-600 sm:inline">⌘ / Ctrl + Enter</span>
        </div>
      </div>
    </section>
  );
}
