import { type ClassValue, clsx } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

const CLOCK_SKEW_GRACE_MS = 120_000;

export function relativeTime(iso?: string | null): string {
  if (!iso) return "—";
  const date = new Date(iso);
  const diff = Date.now() - date.getTime();
  if (Number.isNaN(diff)) return iso;
  // The Sprite clock can run tens of seconds ahead of the browser clock. Clamp
  // small future deltas so newly created items read "just now", not "from now".
  if (diff < 0 && Math.abs(diff) <= CLOCK_SKEW_GRACE_MS) return "just now";
  const abs = Math.abs(diff);
  const suffix = diff >= 0 ? "ago" : "from now";
  if (abs < 10_000) return "just now";
  const minutes = Math.floor(abs / 60_000);
  if (minutes < 1) return `${Math.floor(abs / 1000)}s ${suffix}`;
  if (minutes < 60) return `${minutes}m ${suffix}`;
  const hours = Math.floor(minutes / 60);
  if (hours < 24) return `${hours}h ${suffix}`;
  const days = Math.floor(hours / 24);
  if (days < 14) return `${days}d ${suffix}`;
  return date.toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" });
}

export function formatDateTime(iso?: string | null): string {
  if (!iso) return "—";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  return date.toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function formatDateTimeInTimeZone(iso?: string | null, timeZone?: string | null): string {
  if (!iso) return "—";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  const zone = timeZone?.trim();
  if (!zone) return formatDateTime(iso);
  try {
    return date.toLocaleString(undefined, {
      month: "short",
      day: "numeric",
      hour: "2-digit",
      minute: "2-digit",
      timeZone: zone,
    });
  } catch {
    return formatDateTime(iso);
  }
}

export function formatDateTimeFull(iso?: string | null): string {
  if (!iso) return "—";
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return iso;
  return date.toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  });
}

export function formatBytes(bytes?: number | null): string {
  if (bytes === null || bytes === undefined) return "—";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export function formatDuration(startIso?: string | null, endIso?: string | null): string {
  if (!startIso) return "—";
  const start = new Date(startIso).getTime();
  const end = endIso ? new Date(endIso).getTime() : Date.now();
  if (Number.isNaN(start) || Number.isNaN(end)) return "—";
  const seconds = Math.max(0, (end - start) / 1000);
  if (seconds < 60) return `${seconds.toFixed(1)}s`;
  const minutes = Math.floor(seconds / 60);
  const rest = Math.round(seconds % 60);
  return `${minutes}m ${rest}s`;
}

export function truncate(text: string, max = 120): string {
  if (!text) return "";
  return text.length > max ? `${text.slice(0, max - 1).trimEnd()}…` : text;
}

export function titleCase(value: string): string {
  return value
    .replace(/[_-]+/g, " ")
    .replace(/\b\w/g, (c) => c.toUpperCase());
}

export const TASK_STATUS_META: Record<
  string,
  { label: string; dot: string; badge: string; spin?: boolean }
> = {
  queued: {
    label: "Queued",
    dot: "bg-zinc-400",
    badge: "border-zinc-500/30 bg-zinc-500/10 text-zinc-300",
  },
  planning: {
    label: "Planning",
    dot: "bg-sky-400",
    badge: "border-sky-400/25 bg-sky-400/10 text-sky-300",
    spin: true,
  },
  running: {
    label: "Running",
    dot: "bg-accent-400",
    badge: "border-accent-400/30 bg-accent-500/12 text-accent-200",
    spin: true,
  },
  retrying: {
    label: "Retrying",
    dot: "bg-amber-400",
    badge: "border-amber-400/30 bg-amber-400/10 text-amber-300",
    spin: true,
  },
  awaiting_approval: {
    label: "Awaiting approval",
    dot: "bg-amber-400",
    badge: "border-amber-400/35 bg-amber-400/10 text-amber-200",
  },
  completed: {
    label: "Completed",
    dot: "bg-emerald-400",
    badge: "border-emerald-400/30 bg-emerald-400/10 text-emerald-300",
  },
  failed: {
    label: "Failed",
    dot: "bg-rose-400",
    badge: "border-rose-400/30 bg-rose-400/10 text-rose-300",
  },
  cancelled: {
    label: "Cancelled",
    dot: "bg-zinc-500",
    badge: "border-zinc-500/30 bg-zinc-500/10 text-zinc-400",
  },
  pending: {
    label: "Pending",
    dot: "bg-zinc-500",
    badge: "border-zinc-500/25 bg-zinc-500/10 text-zinc-400",
  },
  awaiting_approval_step: {
    label: "Awaiting approval",
    dot: "bg-amber-400",
    badge: "border-amber-400/35 bg-amber-400/10 text-amber-200",
  },
};

export function taskStatusMeta(status: string) {
  return TASK_STATUS_META[status] || TASK_STATUS_META.queued;
}

export const EVENT_LABELS: Record<string, string> = {
  "task.created": "Task created",
  "task.planning.started": "Planning started",
  "task.plan.created": "Plan created",
  "task.step.started": "Step started",
  "task.tool.called": "Tool called",
  "task.tool.completed": "Tool completed",
  "task.tool.failed": "Tool failed",
  "task.approval.required": "Approval required",
  "task.approval.resolved": "Approval resolved",
  "task.step.completed": "Step completed",
  "task.step.failed": "Step failed",
  "task.step.cancelled": "Step cancelled",
  "task.retry.started": "Retry scheduled",
  "task.completed": "Task completed",
  "task.failed": "Task failed",
  "task.cancelled": "Task cancelled",
  "task.recovery.detected": "Recovery action",
  "task.recovery.resumed": "Recovery resumed",
};

export const EVENT_TONES: Record<string, string> = {
  "task.created": "text-zinc-300 bg-zinc-500/10 border-zinc-500/25",
  "task.planning.started": "text-sky-300 bg-sky-500/10 border-sky-400/25",
  "task.plan.created": "text-sky-300 bg-sky-500/10 border-sky-400/25",
  "task.step.started": "text-accent-200 bg-accent-500/10 border-accent-400/25",
  "task.tool.called": "text-accent-200 bg-accent-500/10 border-accent-400/25",
  "task.tool.completed": "text-emerald-300 bg-emerald-500/10 border-emerald-400/25",
  "task.tool.failed": "text-rose-300 bg-rose-500/10 border-rose-400/25",
  "task.approval.required": "text-amber-200 bg-amber-500/10 border-amber-400/30",
  "task.approval.resolved": "text-emerald-300 bg-emerald-500/10 border-emerald-400/25",
  "task.step.completed": "text-emerald-300 bg-emerald-500/10 border-emerald-400/25",
  "task.step.failed": "text-rose-300 bg-rose-500/10 border-rose-400/25",
  "task.step.cancelled": "text-zinc-400 bg-zinc-500/10 border-zinc-500/25",
  "task.retry.started": "text-amber-200 bg-amber-500/10 border-amber-400/30",
  "task.completed": "text-emerald-300 bg-emerald-500/12 border-emerald-400/30",
  "task.failed": "text-rose-300 bg-rose-500/12 border-rose-400/30",
  "task.cancelled": "text-zinc-400 bg-zinc-500/10 border-zinc-500/25",
  "task.recovery.detected": "text-amber-200 bg-amber-500/10 border-amber-400/30",
  "task.recovery.resumed": "text-sky-300 bg-sky-500/10 border-sky-400/25",
};

export function eventLabel(type: string): string {
  return EVENT_LABELS[type] || titleCase(type.replace(/^task\./, ""));
}

export function eventTone(type: string): string {
  return EVENT_TONES[type] || "text-zinc-300 bg-white/[0.04] border-white/10";
}

export function eventSummary(event: { event_type: string; payload: Record<string, any> }): string {
  const p = event.payload || {};
  switch (event.event_type) {
    case "task.created":
      return truncate(p.objective || "Objective submitted", 140);
    case "task.planning.started":
      return `Planner mode: ${p.planner_mode || "autonomous"}`;
    case "task.plan.created":
      return `${(p.steps || []).length} step plan · ${p.deliverable?.title || p.deliverable?.type || "deliverable"}`;
    case "task.step.started":
      return `Attempt ${p.attempt}/${p.max_attempts} · ${p.tool} — ${p.description || ""}`;
    case "task.tool.called":
      return `${p.tool}${p.input ? ` · ${truncate(JSON.stringify(p.input), 110)}` : ""}`;
    case "task.tool.completed": {
      const status = p.upstream_status ? ` · HTTP ${p.upstream_status}` : "";
      const dur = p.duration_ms !== undefined ? ` · ${p.duration_ms}ms` : "";
      const conn = p.connector ? `${p.connector} gateway` : p.tool;
      const extra =
        p.tool === "research.search"
          ? ` · ${p.result?.source_count ?? 0} sources`
          : p.tool === "research.fetch"
            ? ` · ${p.result?.succeeded ?? 0} pages fetched`
            : p.tool === "artifact.generate_report"
              ? ` · ${p.result?.filename || p.result?.artifact_id || "artifact"}`
              : p.tool === "schedule.create"
                ? ` · next ${p.result?.next_run_at || "—"}`
                : p.tool === "connector.status"
                  ? ` · mode ${p.result?.mode || "unknown"}`
                  : "";
      return truncate(`${conn}${status}${dur}${extra}`, 150);
    }
    case "task.tool.failed":
      return `${p.tool} · ${p.error_code || "error"}: ${truncate(p.message || "", 110)}`;
    case "task.step.completed":
      return `${p.key || ""} ${p.tool || ""} completed in ${p.duration_ms ?? 0}ms`;
    case "task.step.failed":
      return `${p.key || ""} ${p.tool || ""} failed · ${p.error_code || "error"}`;
    case "task.step.cancelled":
      return p.reason || "Step cancelled";
    case "task.approval.required":
      return truncate(p.action_summary || "External action awaiting approval", 150);
    case "task.approval.resolved":
      return `${p.decision || "resolved"}${p.note ? ` · ${p.note}` : ""}`;
    case "task.retry.started":
      return `Attempt ${p.attempt}/${p.max_attempts} failed (${p.error_code}) · retrying in ${p.retry_in_seconds}s`;
    case "task.completed": {
      const count = (p.artifacts || []).length;
      return `${truncate(p.summary || "Task completed", 130)}${count ? ` · ${count} deliverable${count > 1 ? "s" : ""}` : ""}`;
    }
    case "task.failed":
      return `${p.code || "error"} · ${truncate(p.message || "Task failed", 140)}`;
    case "task.cancelled":
      return p.reason || "Cancelled by user";
    case "task.recovery.detected":
      return `${p.action || "recovery"}${p.step_key ? ` · ${p.step_key}` : ""} — ${truncate(p.detail || "", 110)}`;
    case "task.recovery.resumed":
      return `Resumed after restart${(p.pending_steps || []).length ? ` · ${(p.pending_steps || []).length} steps remaining` : ""}`;
    default:
      return truncate(JSON.stringify(p), 140);
  }
}

export function memoryTypeMeta(type: string) {
  switch (type) {
    case "long_term":
      return { label: "Long-term", badge: "border-accent-400/30 bg-accent-500/10 text-accent-200" };
    case "episodic":
      return { label: "Episodic", badge: "border-emerald-400/25 bg-emerald-400/10 text-emerald-300" };
    case "working":
      return { label: "Working", badge: "border-sky-400/25 bg-sky-400/10 text-sky-300" };
    default:
      return { label: titleCase(type), badge: "border-white/10 bg-white/[0.04] text-zinc-300" };
  }
}

export function riskMeta(risk: string) {
  switch (risk) {
    case "external_write":
      return { label: "External write", badge: "border-amber-400/30 bg-amber-400/10 text-amber-200" };
    case "destructive":
      return { label: "Destructive", badge: "border-rose-400/30 bg-rose-400/10 text-rose-300" };
    case "local_write":
      return { label: "Local write", badge: "border-sky-400/25 bg-sky-400/10 text-sky-300" };
    default:
      return { label: "Read", badge: "border-emerald-400/20 bg-emerald-400/[0.07] text-emerald-300" };
  }
}
