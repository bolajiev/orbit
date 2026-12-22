"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { FolderKanban, ShieldCheck } from "lucide-react";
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
      setError("Describe the outcome you want Orbit to complete.");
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
      <div className="relative overflow-hidden rounded-[18px] border border-white/[0.09] bg-gradient-to-b from-ink-800/95 to-ink-900/95 p-4 shadow-[0_1px_0_rgba(255,255,255,0.04)_inset] sm:p-6">
        <div className="pointer-events-none absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-accent-400/45 to-transparent" />
        <div className="mb-4 flex items-end justify-between gap-4">
          <div>
            <h2 className="font-display text-[2.15rem] font-normal leading-none tracking-[-0.01em] text-bone-50 sm:text-[2.45rem]">
              Give Orbit a goal.
            </h2>
            <p className="mt-2 max-w-[54ch] text-[13px] leading-relaxed text-bone-400">
              Orbit plans the work, runs bounded steps with real tools, and reports
              back — even after you close this tab.
            </p>
          </div>
          <span className="hidden shrink-0 pb-1 font-mono text-[10px] text-bone-600 sm:block">
            autonomous · approval-gated writes
          </span>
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
            className="min-h-[112px] border-white/[0.08] bg-ink-950/70 px-4 py-3.5 text-[15px] leading-relaxed placeholder:text-bone-600 focus:border-accent-400/60"
            onKeyDown={(e) => {
              if ((e.metaKey || e.ctrlKey) && e.key === "Enter") {
                submit(e as unknown as React.FormEvent);
              }
            }}
          />
          <div className="mt-3 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex flex-wrap items-center gap-2">
              <div className="relative">
                <FolderKanban className="pointer-events-none absolute left-2.5 top-1/2 z-10 h-3.5 w-3.5 -translate-y-1/2 text-bone-500" />
                <Select
                  value={projectId}
                  onChange={(e) => setProjectId(e.target.value)}
                  className="h-9 w-auto max-w-[220px] rounded-[9px] pl-8 text-xs"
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
                className="inline-flex h-9 items-center gap-1.5 rounded-[9px] border border-white/[0.08] bg-white/[0.02] px-2.5 text-[11px] font-medium text-bone-400"
                title="Orbit runs autonomously; external writes always require explicit approval."
              >
                <ShieldCheck className="h-3.5 w-3.5 text-accent-300" />
                Autonomous
                <span className="hidden text-bone-600 md:inline">
                  · external writes ask first
                </span>
              </span>
            </div>
            <Button
              type="submit"
              variant="primary"
              size="lg"
              loading={busy}
              className="sm:min-w-[128px]"
            >
              {busy ? "Starting…" : "Start task"}
            </Button>
          </div>
        </form>
        <div className="mt-5 flex flex-wrap items-center gap-2 border-t border-white/[0.06] pt-3.5">
          <span className="mr-1 text-[12px] text-bone-500">Try an objective</span>
          {exampleChips.map((chip) => (
            <button
              key={chip.label}
              type="button"
              onClick={() => applyExample(chip.value)}
              className="rounded-[9px] border border-white/[0.08] bg-white/[0.02] px-2.5 py-1.5 text-[11px] text-bone-400 transition hover:border-accent-400/30 hover:bg-accent-400/[0.07] hover:text-accent-100"
            >
              {chip.label}
            </button>
          ))}
          <span className="ml-auto hidden text-[11px] text-bone-600 sm:inline">
            ⌘ / Ctrl + Enter
          </span>
        </div>
      </div>
    </section>
  );
}
