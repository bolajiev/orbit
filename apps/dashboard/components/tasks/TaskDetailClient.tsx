"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  ArrowLeft,
  Ban,
  BrainCircuit,
  CalendarClock,
  CheckCircle2,
  ChevronRight,
  Clock,
  Download,
  FileText,
  FolderKanban,
  Layers,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
  Target,
  Wrench,
  XCircle,
} from "lucide-react";
import { api, errorMessage } from "@/lib/api";
import {
  cn,
  formatBytes,
  formatDateTime,
  formatDateTimeFull,
  formatDateTimeInTimeZone,
  formatDuration,
  memoryTypeMeta,
  relativeTime,
  riskMeta,
  taskStatusMeta,
} from "@/lib/format";
import type {
  Approval,
  Artifact,
  TaskDetail,
  TaskStep,
  TaskEvent,
} from "@/lib/types";
import { useTaskStream } from "@/hooks/useTaskStream";
import { ErrorBanner } from "@/components/layout/PageHeader";
import { Badge, Dot } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { EmptyState } from "@/components/ui/EmptyState";
import { Input } from "@/components/ui/Field";
import { Modal } from "@/components/ui/Modal";
import { SkeletonBlock, Spinner } from "@/components/ui/Spinner";
import { ArtifactPreviewModal } from "./ArtifactPreviewModal";
import { TaskTimeline } from "./TaskTimeline";

const TERMINAL = new Set(["completed", "failed", "cancelled"]);
const ACTIVE = new Set(["queued", "planning", "running", "retrying", "awaiting_approval"]);

function stepResultLine(step: TaskStep): string | null {
  const r = step.result;
  if (!r) return null;
  switch (step.tool_name) {
    case "research.search":
      return `Found ${r.source_count ?? (r.sources || []).length} sources via ${r.provider || "research provider"}.`;
    case "research.fetch":
      return `Fetched ${r.succeeded ?? 0}/${(r.documents || []).length} source pages; extracted claims and pricing mentions.`;
    case "artifact.generate_report":
      return `Saved ${r.filename} (${formatBytes(r.size_bytes)}, ${r.sources_count ?? 0} sources${r.pricing_mentions_found ? ", pricing mention found" : ", no verified pricing found"}).`;
    case "schedule.create":
      return `Schedule ${r.schedule_id} created · next run ${formatDateTime(r.next_run_at)} · ${r.automation_status || "not_configured"}.`;
    case "memory.search":
      return `${r.count ?? 0} relevant memories retrieved.`;
    case "memory.save":
      return `Saved long-term memory ${r.memory_id}.`;
    case "project.get":
      return `Loaded project context${r.project?.name ? `: ${r.project.name}` : ""}.`;
    case "connector.status": {
      const connected = (r.connected || []).map((c: any) => c.name);
      if (connected.length) return `Gateway ${r.mode}: connected ${connected.join(", ")}.`;
      return `Connector gateway ${r.mode}: no connected workspace connector available.`;
    }
    case "connector.read":
      return `Read ${r.item_count ?? (r.items || []).length} items from ${r.connector} through the Sprites connector gateway (HTTP ${r.upstream_status}).`;
    case "github.get_repo_activity":
      return `GitHub gateway HTTP ${r.upstream_status}: ${r.repository} · ${(r.issues || []).length} recent items.`;
    case "github.create_issue":
      return `Created issue #${r.issue_number} (HTTP ${r.upstream_status}): ${r.issue_url}`;
    case "box.list_folder":
      return `Listed ${(r.entries || []).length} entries in Box folder ${r.folder_id} (HTTP ${r.upstream_status}).`;
    case "box.upload_report":
      return `Uploaded ${r.filename} to Box folder ${r.folder_id} · file ${r.box_file_id} (HTTP ${r.upstream_status}).`;
    default:
      return null;
  }
}

function approvalStatusMeta(status: string) {
  switch (status) {
    case "approved":
      return { label: "Approved", badge: "border-emerald-400/25 bg-emerald-400/[0.08] text-emerald-300" };
    case "pending":
      return { label: "Pending", badge: "border-amber-400/30 bg-amber-400/[0.08] text-amber-200" };
    case "rejected":
      return { label: "Rejected", badge: "border-rose-400/30 bg-rose-400/[0.08] text-rose-300" };
    case "superseded":
      return { label: "Superseded", badge: "border-white/10 bg-white/[0.03] text-zinc-400" };
    case "cancelled":
      return { label: "Cancelled", badge: "border-white/10 bg-white/[0.03] text-zinc-500" };
    default:
      return { label: status, badge: "border-white/10 bg-white/[0.03] text-zinc-400" };
  }
}

function MetaRow({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="flex items-start justify-between gap-4 py-2 text-xs">
      <span className="shrink-0 text-zinc-500">{label}</span>
      <span className="min-w-0 break-words text-right text-zinc-200">{children}</span>
    </div>
  );
}

export function TaskDetailClient({ taskId }: { taskId: string }) {
  const [detail, setDetail] = useState<TaskDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [actionError, setActionError] = useState("");
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState<string | null>(null);
  const [cancelOpen, setCancelOpen] = useState(false);
  const [preview, setPreview] = useState<Artifact | null>(null);
  const refreshTimer = useRef<number | null>(null);

  const load = useCallback(
    async (silent = false) => {
      if (!silent) setLoading(true);
      try {
        const data = await api.get<TaskDetail>(`/api/tasks/${encodeURIComponent(taskId)}`);
        setDetail(data);
        setError("");
      } catch (err) {
        setError(errorMessage(err));
      } finally {
        setLoading(false);
      }
    },
    [taskId],
  );

  useEffect(() => {
    load();
  }, [load]);

  const onStreamEvent = useCallback(() => {
    if (refreshTimer.current) window.clearTimeout(refreshTimer.current);
    refreshTimer.current = window.setTimeout(() => {
      load(true);
    }, 140);
  }, [load]);

  const { events, connected, loaded } = useTaskStream(taskId, onStreamEvent);

  const status = detail?.status || "queued";
  const terminal = TERMINAL.has(status);
  const isActive = ACTIVE.has(status);

  useEffect(() => {
    if (!detail || terminal) return;
    const timer = setInterval(() => load(true), 3000);
    return () => clearInterval(timer);
  }, [detail?.status, terminal, load]);

  useEffect(() => {
    return () => {
      if (refreshTimer.current) window.clearTimeout(refreshTimer.current);
    };
  }, []);

  const pendingApproval = useMemo(
    () => detail?.approvals.find((a) => a.status === "pending") || null,
    [detail],
  );
  const latestApprovals = useMemo(
    () => (detail ? [...detail.approvals].sort((a, b) => b.created_at.localeCompare(a.created_at)) : []),
    [detail],
  );
  const scheduleStep = useMemo(
    () => detail?.steps.find((s) => s.tool_name === "schedule.create" && s.result?.schedule_id),
    [detail],
  );
  const failedSteps = useMemo(
    () => (detail?.steps || []).filter((s) => s.error_message),
    [detail],
  );
  const retriedSteps = useMemo(
    () => (detail?.steps || []).filter((s) => s.attempt_count > 1),
    [detail],
  );

  const decide = async (decision: "approve" | "reject") => {
    if (!pendingApproval) return;
    setBusy(decision);
    setActionError("");
    try {
      const payload =
        decision === "approve"
          ? { approval_id: pendingApproval.id, note: note.trim() || undefined }
          : { approval_id: pendingApproval.id, reason: note.trim() || undefined };
      const updated = await api.post<TaskDetail>(
        `/api/tasks/${encodeURIComponent(taskId)}/${decision}`,
        payload,
      );
      setDetail(updated);
      setNote("");
    } catch (err) {
      setActionError(errorMessage(err));
      try {
        setDetail(await api.get<TaskDetail>(`/api/tasks/${encodeURIComponent(taskId)}`));
      } catch {
        /* keep previous */
      }
    } finally {
      setBusy(null);
    }
  };

  const cancelTask = async () => {
    setBusy("cancel");
    setActionError("");
    try {
      const updated = await api.post<TaskDetail>(
        `/api/tasks/${encodeURIComponent(taskId)}/cancel`,
      );
      setDetail(updated);
      setCancelOpen(false);
    } catch (err) {
      setActionError(errorMessage(err));
      setCancelOpen(false);
    } finally {
      setBusy(null);
    }
  };

  if (loading && !detail) {
    return (
      <div className="space-y-4">
        <SkeletonBlock className="h-5 w-24" />
        <SkeletonBlock className="h-9 w-2/3" />
        <div className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_330px]">
          <div className="space-y-4">
            <SkeletonBlock className="h-40" />
            <SkeletonBlock className="h-64" />
            <SkeletonBlock className="h-72" />
          </div>
          <SkeletonBlock className="h-72" />
        </div>
      </div>
    );
  }

  if (!detail) {
    return (
      <div>
        <Link href="/tasks" className="orbit-link inline-flex items-center gap-1.5 text-xs">
          <ArrowLeft className="h-3.5 w-3.5" /> Back to tasks
        </Link>
        <div className="mt-5">
          <ErrorBanner message={error || "Task not found."} />
          <div className="mt-4">
            <Button variant="secondary" size="sm" onClick={() => load()}>
              <RefreshCw className="h-3.5 w-3.5" /> Retry
            </Button>
          </div>
        </div>
      </div>
    );
  }

  const meta = taskStatusMeta(detail.status);
  const interpreted = detail.interpreted;
  const plan = detail.plan;
  const memoryContext = detail.memory_context;
  const scheduleResult = scheduleStep?.result as Record<string, any> | undefined;
  const usageTotal = (detail.usage?.input_tokens || 0) + (detail.usage?.output_tokens || 0);

  return (
    <div className="space-y-5">
      <div>
        <Link
          href="/tasks"
          className="inline-flex items-center gap-1.5 text-xs text-zinc-500 transition hover:text-zinc-200"
        >
          <ArrowLeft className="h-3.5 w-3.5" /> Back to tasks
        </Link>
      </div>

      <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between">
        <div className="min-w-0">
          <div className="mb-2.5 flex flex-wrap items-center gap-2">
            <Badge className={cn(meta.badge, "px-2.5 py-1 text-xs")}>
              <Dot className={meta.dot} pulse={detail.status === "running"} />
              {meta.label}
            </Badge>
            <span className="font-mono text-[11px] text-zinc-600">{detail.id}</span>
            {detail.project_name ? (
              <span className="inline-flex items-center gap-1 rounded-full border border-white/[0.07] bg-white/[0.025] px-2 py-1 text-[11px] text-zinc-400">
                <FolderKanban className="h-3 w-3" />
                {detail.project_name}
              </span>
            ) : null}
            <span className="rounded-full border border-white/[0.07] bg-white/[0.025] px-2 py-1 text-[11px] text-zinc-500">
              {detail.execution_mode}
            </span>
          </div>
          <h1 className="max-w-4xl break-words font-wide text-[1.85rem] font-extrabold leading-[1.06] tracking-[-0.025em] text-bone-50 sm:text-[2.25rem]">
            {detail.objective}
          </h1>
          <div className="mt-2.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] text-zinc-500">
            <span className="inline-flex items-center gap-1">
              <Clock className="h-3 w-3" />
              Created {formatDateTime(detail.created_at)}
            </span>
            {detail.started_at ? (
              <>
                <span className="text-zinc-700">·</span>
                <span>
                  {detail.completed_at
                    ? `Completed in ${formatDuration(detail.started_at, detail.completed_at)}`
                    : `Running for ${formatDuration(detail.started_at)}`}
                </span>
              </>
            ) : null}
            {detail.completed_at ? (
              <>
                <span className="text-zinc-700">·</span>
                <span title={formatDateTimeFull(detail.completed_at)}>
                  {relativeTime(detail.completed_at)}
                </span>
              </>
            ) : null}
          </div>
        </div>
        <div className="flex shrink-0 items-center gap-2">
          {isActive ? (
            <Button
              variant="danger"
              size="sm"
              onClick={() => setCancelOpen(true)}
              disabled={busy !== null}
            >
              <Ban className="h-3.5 w-3.5" />
              Cancel task
            </Button>
          ) : null}
          <Button variant="secondary" size="sm" onClick={() => load(true)} title="Refresh task">
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </Button>
        </div>
      </div>

      {actionError ? <ErrorBanner message={actionError} onDismiss={() => setActionError("")} /> : null}
      {error ? <ErrorBanner message={error} onDismiss={() => setError("")} /> : null}

      <div className="grid grid-cols-1 gap-5 xl:grid-cols-[minmax(0,1fr)_330px]">
        <div className="min-w-0 space-y-5">
          {pendingApproval ? (
            <Card className="border-amber-400/25 bg-gradient-to-b from-amber-400/[0.07] to-ink-850/90">
              <CardContent className="p-5">
                <div className="flex items-start gap-3">
                  <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-[4px] border border-amber-400/30 bg-amber-400/[0.1] text-amber-300">
                    <ShieldAlert className="h-4 w-4" />
                  </div>
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <h2 className="type-wide text-[1.75rem] uppercase text-amber-50">Approval required</h2>
                      <Badge className="border-amber-400/25 bg-amber-400/[0.08] text-amber-200">
                        External write
                      </Badge>
                      <span className="font-mono text-[10px] text-amber-200/50">
                        {pendingApproval.id}
                      </span>
                    </div>
                    <p className="mt-2 break-words text-sm font-medium leading-snug text-zinc-100">
                      {pendingApproval.action_summary}
                    </p>
                    <div className="mt-1.5 flex flex-wrap items-center gap-2 text-[11px] text-zinc-500">
                      {pendingApproval.target ? (
                        <code className="rounded border border-white/[0.08] bg-ink-950/60 px-1.5 py-0.5 font-mono text-[10px] text-zinc-300">
                          target: {pendingApproval.target}
                        </code>
                      ) : null}
                      <span>
                        Approval is bound to the exact action arguments. If they change, Orbit asks
                        again.
                      </span>
                    </div>
                    <div className="mt-4 flex flex-col gap-2 sm:flex-row sm:items-center">
                      <Input
                        value={note}
                        onChange={(e) => setNote(e.target.value)}
                        placeholder="Optional note or rejection reason…"
                        className="h-9 flex-1"
                        maxLength={500}
                      />
                      <div className="flex items-center gap-2">
                        <Button
                          variant="secondary"
                          size="md"
                          onClick={() => decide("reject")}
                          loading={busy === "reject"}
                          disabled={busy !== null}
                        >
                          Reject
                        </Button>
                        <Button
                          variant="primary"
                          size="md"
                          onClick={() => decide("approve")}
                          loading={busy === "approve"}
                          disabled={busy !== null}
                          className="min-w-[120px]"
                        >
                          <ShieldCheck className="h-3.5 w-3.5" />
                          Approve action
                        </Button>
                      </div>
                    </div>
                  </div>
                </div>
              </CardContent>
            </Card>
          ) : null}

          {status === "awaiting_approval" && !pendingApproval ? (
            <Card className="border-amber-400/20">
              <CardContent className="flex items-center gap-2.5 p-4 text-xs text-amber-200">
                <AlertTriangle className="h-4 w-4" />
                Task is awaiting approval, but no pending approval record was found. Try refreshing.
              </CardContent>
            </Card>
          ) : null}

          {status === "completed" ? (
            <Card className="border-emerald-400/20 bg-gradient-to-b from-emerald-400/[0.06] to-ink-850/90">
              <CardContent className="p-5">
                <div className="flex items-start gap-3">
                  <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-[4px] border border-emerald-400/25 bg-emerald-400/[0.1] text-emerald-300">
                    <CheckCircle2 className="h-4 w-4" />
                  </div>
                  <div className="min-w-0">
                    <h2 className="type-wide text-[1.85rem] uppercase text-emerald-50">Task completed</h2>
                    <p className="mt-1.5 break-words text-sm leading-relaxed text-zinc-200">
                      {detail.result_summary || "Orbit completed this objective."}
                    </p>
                    <div className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] text-zinc-500">
                      <span>Duration {formatDuration(detail.started_at, detail.completed_at)}</span>
                      <span className="text-zinc-700">·</span>
                      <span>
                        {detail.steps.filter((s) => s.status === "completed").length} steps completed
                      </span>
                      {detail.artifacts.length > 0 ? (
                        <>
                          <span className="text-zinc-700">·</span>
                          <span>
                            {detail.artifacts.length} deliverable{detail.artifacts.length > 1 ? "s" : ""}
                          </span>
                        </>
                      ) : null}
                    </div>
                  </div>
                </div>
              </CardContent>
            </Card>
          ) : null}

          {status === "failed" ? (
            <Card className="border-rose-400/25 bg-gradient-to-b from-rose-400/[0.06] to-ink-850/90">
              <CardContent className="p-5">
                <div className="flex items-start gap-3">
                  <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-[4px] border border-rose-400/25 bg-rose-400/[0.1] text-rose-300">
                    <XCircle className="h-4 w-4" />
                  </div>
                  <div className="min-w-0">
                    <h2 className="type-wide text-[1.85rem] uppercase text-rose-50">
                      Task failed{" "}
                      {detail.error_code ? (
                        <code className="ml-1 rounded border border-rose-400/20 bg-rose-500/[0.08] px-1.5 py-0.5 font-mono text-[10px] text-rose-200">
                          {detail.error_code}
                        </code>
                      ) : null}
                    </h2>
                    <p className="mt-1.5 break-words text-sm leading-relaxed text-rose-100/80">
                      {detail.error_message || "Orbit could not complete this objective."}
                    </p>
                    <p className="mt-2 text-[11px] text-zinc-500">
                      Orbit stopped cleanly and preserved all completed steps and events for inspection.
                    </p>
                  </div>
                </div>
              </CardContent>
            </Card>
          ) : null}

          {status === "cancelled" ? (
            <Card className="border-white/[0.08]">
              <CardContent className="flex items-start gap-3 p-5">
                <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-[4px] border border-white/10 bg-white/[0.04] text-zinc-400">
                  <Ban className="h-4 w-4" />
                </div>
                <div>
                  <h2 className="type-wide text-[1.85rem] uppercase text-bone-100">Task cancelled</h2>
                  <p className="mt-1 text-xs leading-relaxed text-zinc-500">
                    Cancellation was acknowledged at {formatDateTime(detail.completed_at)}. No new
                    steps started after cancellation; any in-flight call was marked cancelled.
                  </p>
                </div>
              </CardContent>
            </Card>
          ) : null}

          {/* Interpreted goal */}
          <Card>
            <CardHeader>
              <div>
                <CardTitle>Goal interpretation</CardTitle>
                <p className="mt-1 text-xs text-zinc-500">
                  What Orbit understood before planning. The parser never executes tools.
                </p>
              </div>
              <span className="inline-flex h-7 w-7 items-center justify-center rounded-[3px] border border-white/[0.07] bg-white/[0.025] text-zinc-500">
                <Target className="h-3.5 w-3.5" />
              </span>
            </CardHeader>
            <CardContent className="pt-4">
              {interpreted ? (
                <div className="space-y-4">
                  <div className="grid gap-4 sm:grid-cols-2">
                    <div>
                      <div className="orbit-label">Interpreted objective</div>
                      <p className="text-[13px] leading-relaxed text-zinc-300">
                        {interpreted.objective}
                      </p>
                    </div>
                    <div>
                      <div className="orbit-label">Deliverable</div>
                      <p className="text-[13px] leading-relaxed text-zinc-300">
                        {interpreted.deliverable?.title || "—"}
                      </p>
                      <div className="mt-1 font-mono text-[10px] uppercase tracking-wide text-zinc-600">
                        {interpreted.deliverable?.type}
                      </div>
                    </div>
                  </div>
                  {interpreted.constraints?.length ? (
                    <div>
                      <div className="orbit-label">Constraints</div>
                      <div className="flex flex-wrap gap-1.5">
                        {interpreted.constraints.map((c, i) => (
                          <span key={i} className="orbit-chip">
                            {c}
                          </span>
                        ))}
                      </div>
                    </div>
                  ) : null}
                  {interpreted.risk_indicators?.length ? (
                    <div>
                      <div className="orbit-label">Risk signals</div>
                      <div className="flex flex-wrap gap-1.5">
                        {interpreted.risk_indicators.map((r) => (
                          <Badge
                            key={r}
                            className="border-amber-400/25 bg-amber-400/[0.07] text-amber-200"
                          >
                            {r.replace(/_/g, " ")}
                          </Badge>
                        ))}
                      </div>
                    </div>
                  ) : null}
                  {interpreted.ambiguities?.length ? (
                    <div className="rounded-[3px] border border-sky-400/20 bg-sky-400/[0.04] px-3 py-2 text-xs text-sky-200/90">
                      <span className="font-medium">Clarification notes:</span>{" "}
                      {interpreted.ambiguities.join(" ")}
                    </div>
                  ) : null}
                </div>
              ) : (
                <p className="text-xs text-zinc-500">Interpretation is not available yet.</p>
              )}

              <div className="mt-4 border-t border-white/[0.05] pt-4">
                <div className="mb-2 flex items-center gap-2">
                  <BrainCircuit className="h-3.5 w-3.5 text-zinc-500" />
                  <span className="text-xs font-medium text-zinc-300">
                    Memory retrieved before planning
                  </span>
                  <span className="orbit-chip ml-auto">{memoryContext?.count ?? 0} records</span>
                </div>
                {memoryContext?.memories?.length ? (
                  <div className="space-y-1.5">
                    {memoryContext.memories.slice(0, 4).map((memory) => {
                      const mm = memoryTypeMeta(memory.memory_type || "long_term");
                      return (
                        <div
                          key={memory.id}
                          className="rounded-[3px] border border-white/[0.05] bg-white/[0.015] px-3 py-2 text-[11px] leading-relaxed text-zinc-400"
                        >
                          <Badge className={cn(mm.badge, "mr-2")}>{mm.label}</Badge>
                          {memory.content}
                        </div>
                      );
                    })}
                    {memoryContext.memories.length > 4 ? (
                      <details>
                        <summary className="cursor-pointer text-[11px] text-zinc-600 hover:text-zinc-400">
                          Show {memoryContext.memories.length - 4} more retrieved memories
                        </summary>
                        <div className="mt-1.5 space-y-1.5">
                          {memoryContext.memories.slice(4).map((memory) => {
                            const mm = memoryTypeMeta(memory.memory_type || "long_term");
                            return (
                              <div
                                key={memory.id}
                                className="rounded-[3px] border border-white/[0.05] bg-white/[0.015] px-3 py-2 text-[11px] leading-relaxed text-zinc-400"
                              >
                                <Badge className={cn(mm.badge, "mr-2")}>{mm.label}</Badge>
                                {memory.content}
                              </div>
                            );
                          })}
                        </div>
                      </details>
                    ) : null}
                  </div>
                ) : (
                  <p className="text-[11px] text-zinc-600">No relevant memories were retrieved.</p>
                )}
              </div>
            </CardContent>
          </Card>

          {/* Plan */}
          <Card>
            <CardHeader className="pb-4">
              <div>
                <CardTitle>Plan</CardTitle>
                <p className="mt-1 text-xs text-zinc-500">
                  {plan?.steps?.length
                    ? `${plan.steps.length} bounded steps · deliverable “${plan.deliverable?.title}”`
                    : "No plan has been persisted yet."}
                </p>
              </div>
              <span className="inline-flex h-7 w-7 items-center justify-center rounded-[3px] border border-white/[0.07] bg-white/[0.025] text-zinc-500">
                <Layers className="h-3.5 w-3.5" />
              </span>
            </CardHeader>
            {plan?.notes?.length ? (
              <div className="mx-5 mb-1 rounded-[3px] border border-sky-400/20 bg-sky-400/[0.04] px-3 py-2 text-[11px] leading-relaxed text-sky-200/90">
                {plan.notes.map((n, i) => (
                  <div key={i}>{n}</div>
                ))}
              </div>
            ) : null}
            {detail.steps.length > 0 ? (
              <div className="mt-1 divide-y divide-white/[0.05] border-t border-white/[0.06]">
                {detail.steps.map((step) => {
                  const sm = taskStatusMeta(step.status);
                  const rm = riskMeta(step.risk);
                  const resultLine = stepResultLine(step);
                  return (
                    <div key={step.id} className="px-5 py-4">
                      <div className="flex items-start gap-3">
                        <span className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-[3px] border border-white/[0.07] bg-white/[0.025] font-mono text-[10px] text-zinc-400">
                          {String(step.sequence).padStart(2, "0")}
                        </span>
                        <div className="min-w-0 flex-1">
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="text-[13px] font-medium leading-snug text-zinc-100">
                              {step.description}
                            </span>
                            <Badge className={sm.badge}>
                              <Dot className={sm.dot} pulse={step.status === "running"} />
                              {sm.label}
                            </Badge>
                          </div>
                          <div className="mt-1.5 flex flex-wrap items-center gap-1.5 text-[11px] text-zinc-500">
                            <code className="rounded border border-white/[0.07] bg-white/[0.03] px-1.5 py-0.5 font-mono text-[10px] text-zinc-300">
                              {step.tool_name}
                            </code>
                            <Badge className={rm.badge}>{rm.label}</Badge>
                            <span className="font-mono">
                              attempt {step.attempt_count}/{step.max_attempts}
                            </span>
                            <span className="text-zinc-700">·</span>
                            <span>{step.timeout_seconds}s timeout</span>
                            {step.key ? (
                              <>
                                <span className="text-zinc-700">·</span>
                                <span className="font-mono text-zinc-600">{step.key}</span>
                              </>
                            ) : null}
                            {step.depends_on?.length ? (
                              <>
                                <span className="text-zinc-700">·</span>
                                <span>depends on {step.depends_on.join(", ")}</span>
                              </>
                            ) : null}
                          </div>
                          {step.expected_output ? (
                            <p className="mt-1.5 text-[11px] leading-relaxed text-zinc-500">
                              Expected: {step.expected_output}
                            </p>
                          ) : null}
                          {resultLine ? (
                            <p className="mt-1 break-words text-[11px] leading-relaxed text-emerald-300/80">
                              {resultLine}
                            </p>
                          ) : null}
                          {step.error_message ? (
                            <div className="mt-2 rounded-[3px] border border-rose-400/20 bg-rose-500/[0.06] px-3 py-2 text-[11px] leading-relaxed text-rose-200">
                              <span className="font-mono text-[10px] text-rose-300/80">
                                {step.error_code}
                              </span>{" "}
                              {step.error_message}
                            </div>
                          ) : null}
                          <details className="mt-2">
                            <summary className="cursor-pointer text-[10px] uppercase tracking-[0.08em] text-zinc-600 transition hover:text-zinc-400">
                              Arguments
                            </summary>
                            <pre className="orbit-json mt-1.5">
                              {JSON.stringify(step.arguments, null, 2)}
                            </pre>
                          </details>
                        </div>
                      </div>
                    </div>
                  );
                })}
              </div>
            ) : (
              <CardContent className="pt-2">
                <EmptyState
                  compact
                  icon={<Layers className="h-4 w-4" />}
                  title="Plan not created yet"
                  description="Orbit will interpret the objective, retrieve memory and persist a validated plan."
                />
              </CardContent>
            )}
          </Card>

          {/* Timeline */}
          <Card className="overflow-hidden">
            <TaskTimeline
              events={events}
              loading={!loaded}
              connected={connected}
              terminal={terminal}
            />
          </Card>

          {/* Deliverables */}
          {detail.artifacts.length > 0 ? (
            <Card>
              <CardHeader>
                <div>
                  <CardTitle>Deliverables</CardTitle>
                  <p className="mt-1 text-xs text-zinc-500">
                    Saved on Orbit&apos;s durable filesystem and linked to this task.
                  </p>
                </div>
                <FileText className="h-4 w-4 text-zinc-600" />
              </CardHeader>
              <CardContent className="space-y-2.5 pt-4">
                {detail.artifacts.map((artifact) => (
                  <div
                    key={artifact.id}
                    className="flex flex-col gap-3 rounded-[3px] border border-white/[0.07] bg-white/[0.02] p-3.5 sm:flex-row sm:items-center"
                  >
                    <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-[3px] border border-accent-400/20 bg-accent-500/[0.08] text-accent-300">
                      <FileText className="h-4 w-4" />
                    </div>
                    <div className="min-w-0 flex-1">
                      <div className="truncate text-sm font-medium text-zinc-100">
                        {artifact.title || artifact.filename}
                      </div>
                      <div className="mt-0.5 flex flex-wrap items-center gap-x-2 gap-y-0.5 font-mono text-[10px] text-zinc-500">
                        <span className="truncate">{artifact.filename}</span>
                        <span className="text-zinc-700">·</span>
                        <span>{formatBytes(artifact.size_bytes)}</span>
                        <span className="text-zinc-700">·</span>
                        <span>{formatDateTime(artifact.created_at)}</span>
                      </div>
                    </div>
                    <div className="flex shrink-0 items-center gap-2">
                      <Button variant="secondary" size="sm" onClick={() => setPreview(artifact)}>
                        View report
                      </Button>
                      <a
                        href={`/api/artifacts/${artifact.id}/download`}
                        className="inline-flex h-8 items-center gap-1.5 rounded-[3px] border border-accent-400/25 bg-accent-500/[0.08] px-3 text-xs font-medium text-accent-100 transition hover:bg-accent-500/15"
                      >
                        <Download className="h-3.5 w-3.5" />
                        Download
                      </a>
                    </div>
                  </div>
                ))}
              </CardContent>
            </Card>
          ) : null}
        </div>

        {/* Sidebar */}
        <div className="min-w-0 space-y-5">
          <Card>
            <CardHeader className="pb-3">
              <CardTitle>Task details</CardTitle>
            </CardHeader>
            <CardContent className="divide-y divide-white/[0.05] pt-1 text-xs">
              <MetaRow label="Status">
                <Badge className={meta.badge}>
                  <Dot className={meta.dot} pulse={detail.status === "running"} />
                  {meta.label}
                </Badge>
              </MetaRow>
              <MetaRow label="Task ID">
                <span className="font-mono text-[11px] text-zinc-400">{detail.id}</span>
              </MetaRow>
              <MetaRow label="Project">
                {detail.project_name || <span className="text-zinc-600">None</span>}
              </MetaRow>
              <MetaRow label="Mode">{detail.execution_mode}</MetaRow>
              <MetaRow label="Created">{formatDateTime(detail.created_at)}</MetaRow>
              <MetaRow label="Started">{formatDateTime(detail.started_at)}</MetaRow>
              <MetaRow label="Completed">{formatDateTime(detail.completed_at)}</MetaRow>
              <MetaRow label="Duration">
                {detail.started_at
                  ? formatDuration(detail.started_at, detail.completed_at)
                  : "—"}
              </MetaRow>
              {usageTotal > 0 ? (
                <MetaRow label="Model usage">
                  <span className="font-mono text-[11px]">
                    {usageTotal} tokens · ${(detail.usage.estimated_cost || 0).toFixed(4)}
                  </span>
                </MetaRow>
              ) : null}
            </CardContent>
          </Card>

          {scheduleResult ? (
            <Card className="border-sky-400/20 bg-sky-400/[0.03]">
              <CardHeader className="pb-3">
                <div>
                  <CardTitle>Scheduled work</CardTitle>
                  <p className="mt-1 text-xs text-zinc-500">Durable follow-up created by this task.</p>
                </div>
                <CalendarClock className="h-4 w-4 text-sky-300/80" />
              </CardHeader>
              <CardContent className="pt-1 text-xs">
                <div className="space-y-2">
                  <div className="text-sm font-medium text-zinc-100">
                    {scheduleResult.name || "Scheduled follow-up"}
                  </div>
                  <p className="text-[11px] leading-relaxed text-zinc-400">
                    {scheduleResult.objective}
                  </p>
                  <div className="flex flex-wrap items-center gap-1.5 pt-1">
                    <Badge className="border-sky-400/25 bg-sky-400/[0.08] font-mono text-sky-200">
                      {scheduleResult.kind === "once"
                        ? formatDateTimeInTimeZone(
                            scheduleResult.next_run_at,
                            scheduleResult.timezone,
                          )
                        : scheduleResult.schedule_expression}
                    </Badge>
                    <span className="text-[11px] text-zinc-500">{scheduleResult.timezone}</span>
                  </div>
                  <div className="rounded-[3px] border border-white/[0.06] bg-ink-950/50 px-3 py-2 text-[11px] leading-relaxed text-zinc-400">
                    {scheduleResult.automation_status === "registered"
                      ? "Fly Sprite Automation registered."
                      : scheduleResult.automation_status === "error"
                        ? `Sprite Automation registration issue: ${scheduleResult.automation_detail || "unavailable"}. SQLite scheduler remains active.`
                        : scheduleResult.automation_detail ||
                          "SQLite-backed scheduler active; Sprite Automations will register inside a configured Sprite."}
                  </div>
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-mono text-[10px] text-zinc-600">
                      {scheduleResult.schedule_id}
                    </span>
                    <Link
                      href="/overview"
                      className="text-[10px] font-medium text-zinc-400 underline-offset-2 hover:text-accent-200 hover:underline"
                    >
                      Manage schedules on Overview
                    </Link>
                  </div>
                </div>
              </CardContent>
            </Card>
          ) : null}

          <Card>
            <CardHeader className="pb-3">
              <div>
                <CardTitle>Approvals</CardTitle>
                <p className="mt-1 text-xs text-zinc-500">
                  External writes require explicit approval bound to exact arguments.
                </p>
              </div>
              <ShieldCheck className="h-4 w-4 text-zinc-600" />
            </CardHeader>
            <CardContent className="pt-2">
              {latestApprovals.length === 0 ? (
                <p className="rounded-[3px] border border-white/[0.05] bg-white/[0.015] px-3 py-2.5 text-[11px] leading-relaxed text-zinc-500">
                  {detail.status === "failed" && detail.steps.length === 0
                    ? "No approvals were requested — this task failed before any steps could run."
                    : "No approvals requested. This task only used read or local tools."}
                </p>
              ) : (
                <div className="space-y-3">
                  {latestApprovals.map((approval: Approval) => {
                    const am = approvalStatusMeta(approval.status);
                    return (
                      <div
                        key={approval.id}
                        className="rounded-[3px] border border-white/[0.06] bg-white/[0.015] p-3"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <Badge className={am.badge}>{am.label}</Badge>
                          <span className="text-[10px] text-zinc-600">
                            {relativeTime(approval.resolved_at || approval.created_at)}
                          </span>
                        </div>
                        <p className="mt-2 break-words text-[11px] leading-relaxed text-zinc-300">
                          {approval.action_summary}
                        </p>
                        {approval.target ? (
                          <div className="mt-1 font-mono text-[10px] text-zinc-500">
                            {approval.target}
                          </div>
                        ) : null}
                        <div className="mt-1.5 font-mono text-[10px] text-zinc-600">
                          binding {approval.action_hash.slice(0, 16)}…
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </CardContent>
          </Card>

          {failedSteps.length > 0 || retriedSteps.length > 0 ? (
            <Card>
              <CardHeader className="pb-3">
                <div>
                  <CardTitle>Retries &amp; errors</CardTitle>
                  <p className="mt-1 text-xs text-zinc-500">
                    Failures persisted with each step; bounded exponential backoff.
                  </p>
                </div>
                <Wrench className="h-4 w-4 text-zinc-600" />
              </CardHeader>
              <CardContent className="space-y-2.5 pt-2">
                {detail.steps
                  .filter((s) => s.error_message || s.attempt_count > 1)
                  .map((step) => (
                    <div
                      key={step.id}
                      className="rounded-[3px] border border-white/[0.06] bg-white/[0.015] p-3 text-[11px]"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-mono text-[10px] text-zinc-500">{step.key}</span>
                        <span className="font-mono text-[10px] text-zinc-500">
                          attempts {step.attempt_count}/{step.max_attempts}
                        </span>
                      </div>
                      <div className="mt-1 text-zinc-300">{step.tool_name}</div>
                      {step.error_message ? (
                        <p className="mt-1 break-words leading-relaxed text-rose-200/80">
                          <span className="font-mono text-[10px] text-rose-300/70">
                            {step.error_code}
                          </span>{" "}
                          {step.error_message}
                        </p>
                      ) : (
                        <p className="mt-1 text-zinc-500">Recovered after a retry.</p>
                      )}
                    </div>
                  ))}
              </CardContent>
            </Card>
          ) : null}
        </div>
      </div>

      <Modal
        open={cancelOpen}
        onClose={() => setCancelOpen(false)}
        title="Cancel this task?"
        description="Cancellation is persisted immediately. No new steps will start after it is acknowledged."
      >
        <div className="space-y-4">
          <p className="text-xs leading-relaxed text-zinc-400">
            Orbit will mark pending steps cancelled and stop after any in-flight tool call returns.
            Completed steps and persisted events remain available.
          </p>
          <div className="flex justify-end gap-2">
            <Button variant="secondary" size="sm" onClick={() => setCancelOpen(false)}>
              Keep running
            </Button>
            <Button variant="danger" size="sm" onClick={cancelTask} loading={busy === "cancel"}>
              <Ban className="h-3.5 w-3.5" />
              Cancel task
            </Button>
          </div>
        </div>
      </Modal>

      <ArtifactPreviewModal artifact={preview} onClose={() => setPreview(null)} />
    </div>
  );
}
