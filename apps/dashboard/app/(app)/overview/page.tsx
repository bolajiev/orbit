"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  Activity,
  ArrowRight,
  CalendarClock,
  CheckCircle2,
  Download,
  FileText,
  FolderKanban,
  Layers,
  ListChecks,
  RefreshCw,
} from "lucide-react";
import { api, errorMessage } from "@/lib/api";
import {
  cn,
  eventLabel,
  eventSummary,
  formatBytes,
  formatDateTimeInTimeZone,
  relativeTime,
  taskStatusMeta,
  truncate,
} from "@/lib/format";
import type {
  ActivityEvent,
  AgentStatus,
  Artifact,
  Project,
  Schedule,
  TaskSummary,
} from "@/lib/types";
import { PageHeader, ErrorBanner } from "@/components/layout/PageHeader";
import { ObjectiveComposer } from "@/components/dashboard/ObjectiveComposer";
import { ScheduleActions } from "@/components/schedules/ScheduleActions";
import { EventIcon } from "@/components/activity/EventIcon";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { Button } from "@/components/ui/Button";
import { Badge, Dot } from "@/components/ui/Badge";
import { EmptyState } from "@/components/ui/EmptyState";
import { SkeletonBlock } from "@/components/ui/Spinner";
import { useAuth } from "@/components/layout/AuthContext";

const ACTIVE_STATUSES = new Set(["queued", "planning", "running", "retrying", "awaiting_approval"]);

export default function OverviewPage() {
  const { user } = useAuth();
  const [projects, setProjects] = useState<Project[]>([]);
  const [agent, setAgent] = useState<AgentStatus | null>(null);
  const [tasks, setTasks] = useState<TaskSummary[]>([]);
  const [activity, setActivity] = useState<ActivityEvent[]>([]);
  const [schedules, setSchedules] = useState<Schedule[]>([]);
  const [artifacts, setArtifacts] = useState<Artifact[]>([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState("");

  const load = useCallback(async (manual = false) => {
    if (manual) setRefreshing(true);
    try {
      const [projectsRes, agentRes, tasksRes, activityRes, schedulesRes, artifactsRes] =
        await Promise.all([
          api.get<{ projects: Project[] }>("/api/projects"),
          api.get<AgentStatus>("/api/agent/status"),
          api.get<{ tasks: TaskSummary[] }>("/api/tasks?limit=20&sort=updated_desc"),
          api.get<{ events: ActivityEvent[] }>("/api/activity?limit=8"),
          api.get<{ schedules: Schedule[] }>("/api/schedules"),
          api.get<{ artifacts: Artifact[]; count: number }>("/api/artifacts?limit=100"),
        ]);
      setProjects(projectsRes.projects || []);
      setAgent(agentRes);
      setTasks(tasksRes.tasks || []);
      setActivity(activityRes.events || []);
      setSchedules(schedulesRes.schedules || []);
      setArtifacts(artifactsRes.artifacts || []);
      setError("");
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, []);

  useEffect(() => {
    load();
    const timer = setInterval(() => load(), 5000);
    const refreshOnFocus = () => load();
    const refreshOnVisible = () => {
      if (!document.hidden) load();
    };
    window.addEventListener("focus", refreshOnFocus);
    document.addEventListener("visibilitychange", refreshOnVisible);
    return () => {
      clearInterval(timer);
      window.removeEventListener("focus", refreshOnFocus);
      document.removeEventListener("visibilitychange", refreshOnVisible);
    };
  }, [load]);

  const activeTasks = tasks.filter((t) => ACTIVE_STATUSES.has(t.status));
  const enabledSchedules = schedules
    .filter((s) => s.enabled && s.next_run_at)
    .sort((a, b) => (a.next_run_at || "").localeCompare(b.next_run_at || ""));
  const upcoming = [...schedules]
    .sort((a, b) => {
      if (a.enabled !== b.enabled) return a.enabled ? -1 : 1;
      return (a.next_run_at || "9999").localeCompare(b.next_run_at || "9999");
    })
    .slice(0, 4);
  const recentArtifacts = artifacts.slice(0, 4);
  const completedCount = agent?.task_counts?.completed || 0;
  const firstName = (user?.display_name || user?.email.split("@")[0] || "there").split(" ")[0];

  const stats = [
    {
      label: "Agent runtime",
      value: agent ? "Online" : loading ? "…" : "—",
      detail: agent
        ? `${agent.current_task_count} executing · ${agent.queue_count} queued`
        : "Checking runtime",
      icon: Activity,
      live: true,
    },
    {
      label: "Active tasks",
      value: String(activeTasks.length),
      detail: `${completedCount} completed total`,
      icon: ListChecks,
    },
    {
      label: "Scheduled work",
      value: String(enabledSchedules.length),
      detail: enabledSchedules[0]?.next_run_at
        ? `Next ${relativeTime(enabledSchedules[0].next_run_at)}`
        : "Nothing scheduled",
      icon: CalendarClock,
    },
    {
      label: "Deliverables",
      value: String(artifacts.length),
      detail: recentArtifacts[0]?.created_at
        ? `Latest ${relativeTime(recentArtifacts[0].created_at)}`
        : "No reports yet",
      icon: FileText,
    },
  ];

  return (
    <div>
      <PageHeader
        title="Overview"
        description={`Welcome back, ${firstName}. Orbit is running on your persistent workspace.`}
        actions={
          <Button
            variant="secondary"
            size="sm"
            onClick={() => load(true)}
            disabled={refreshing}
            title="Refresh overview"
          >
            <RefreshCw className={cn("h-3.5 w-3.5", refreshing && "animate-spin")} />
            Refresh
          </Button>
        }
      />

      <div className="space-y-5">
        <ObjectiveComposer projects={projects} onCreated={() => load()} />
        {error ? <ErrorBanner message={error} onDismiss={() => setError("")} /> : null}

        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
          {stats.map((stat) => {
            const Icon = stat.icon;
            return (
              <div key={stat.label} className="orbit-card p-4">
                <div className="flex items-center justify-between gap-3">
                  <span className="font-mono text-[9.5px] uppercase tracking-[0.07em] text-bone-500">
                    {stat.label}
                  </span>
                  <Icon className="h-3.5 w-3.5 text-bone-600" />
                </div>
                <div className="mt-3 flex items-baseline gap-2">
                  <span className="type-wide text-[2.2rem] uppercase text-bone-50">
                    {loading ? "…" : stat.value}
                  </span>
                  {stat.live ? <Dot className="bg-signal-500" pulse /> : null}
                </div>
                <div className="mt-2 truncate font-mono text-[10px] uppercase tracking-[0.02em] text-bone-500">
                  {stat.detail}
                </div>
              </div>
            );
          })}
        </div>

        <div className="grid grid-cols-1 gap-5 xl:grid-cols-[minmax(0,1.55fr)_minmax(320px,1fr)]">
          <div className="min-w-0 space-y-5">
            <Card>
              <CardHeader>
                <div>
                  <CardTitle>Active tasks</CardTitle>
                  <p className="mt-1 text-xs text-zinc-500">
                    Work currently owned by the Orbit runtime.
                  </p>
                </div>
                <Link
                  href="/tasks"
                  className="inline-flex items-center gap-1 text-xs font-medium text-zinc-400 transition hover:text-accent-200"
                >
                  All tasks <ArrowRight className="h-3 w-3" />
                </Link>
              </CardHeader>
              <CardContent className="pt-4">
                {loading ? (
                  <div className="space-y-3">
                    <SkeletonBlock className="h-14" />
                    <SkeletonBlock className="h-14" />
                  </div>
                ) : activeTasks.length === 0 ? (
                  <EmptyState
                    compact
                    icon={<Layers className="h-4 w-4" />}
                    title="No active tasks"
                    description="Give Orbit an objective in the composer above and its execution timeline will appear here."
                  />
                ) : (
                  <div className="divide-y divide-white/[0.05]">
                    {activeTasks.map((task) => {
                      const meta = taskStatusMeta(task.status);
                      const total = task.step_count || 0;
                      const done = task.completed_steps || 0;
                      const pct = total > 0 ? Math.round((done / total) * 100) : 0;
                      return (
                        <Link
                          key={task.id}
                          href={`/tasks/${task.id}`}
                          className="group block py-3 first:pt-0 last:pb-0"
                        >
                          <div className="flex items-start justify-between gap-3">
                            <div className="min-w-0">
                              <div className="flex flex-wrap items-center gap-2">
                                <Badge className={meta.badge}>
                                  <Dot className={meta.dot} pulse={task.status === "running"} />
                                  {meta.label}
                                </Badge>
                                {task.project_name ? (
                                  <span className="inline-flex items-center gap-1 text-[11px] text-zinc-500">
                                    <FolderKanban className="h-3 w-3" />
                                    {task.project_name}
                                  </span>
                                ) : null}
                              </div>
                              <p className="mt-1.5 line-clamp-2 text-sm font-medium leading-snug text-zinc-200 transition group-hover:text-white">
                                {task.objective}
                              </p>
                            </div>
                            <div className="shrink-0 text-right">
                              <div className="font-mono text-[11px] text-zinc-500">
                                {done}/{total || "—"} steps
                              </div>
                              <div className="mt-1 text-[11px] text-zinc-600">
                                {relativeTime(task.updated_at)}
                              </div>
                            </div>
                          </div>
                          <div className="mt-2.5 h-1 overflow-hidden rounded-full bg-white/[0.05]">
                            <div
                              className="h-full rounded-full bg-gradient-to-r from-accent-500 to-accent-300 transition-all duration-500"
                              style={{ width: `${Math.max(pct, task.status === "running" ? 6 : 0)}%` }}
                            />
                          </div>
                        </Link>
                      );
                    })}
                  </div>
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <div>
                  <CardTitle>Recent deliverables</CardTitle>
                  <p className="mt-1 text-xs text-zinc-500">
                    Reports saved on Orbit&apos;s durable filesystem.
                  </p>
                </div>
                <Link
                  href="/artifacts"
                  className="inline-flex items-center gap-1 text-xs font-medium text-zinc-400 transition hover:text-accent-200"
                >
                  All deliverables <ArrowRight className="h-3 w-3" />
                </Link>
              </CardHeader>
              <CardContent className="pt-4">
                {loading ? (
                  <SkeletonBlock className="h-14" />
                ) : recentArtifacts.length === 0 ? (
                  <EmptyState
                    compact
                    icon={<FileText className="h-4 w-4" />}
                    title="No deliverables yet"
                    description="Completed research and reporting tasks save Markdown artifacts here."
                  />
                ) : (
                  <div className="divide-y divide-white/[0.05]">
                    {recentArtifacts.map((artifact) => (
                      <div
                        key={artifact.id}
                        className="flex items-center gap-3 py-3 first:pt-0 last:pb-0"
                      >
                        <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-[3px] border border-accent-400/20 bg-accent-500/[0.08] text-accent-300">
                          <FileText className="h-4 w-4" />
                        </div>
                        <div className="min-w-0 flex-1">
                          <div className="truncate text-sm font-medium text-zinc-200">
                            {artifact.title || artifact.filename}
                          </div>
                          <div className="mt-0.5 flex items-center gap-2 text-[11px] text-zinc-500">
                            <span className="truncate">{artifact.task_objective || "Task deliverable"}</span>
                            <span className="text-zinc-700">·</span>
                            <span className="shrink-0">{formatBytes(artifact.size_bytes)}</span>
                            <span className="text-zinc-700">·</span>
                            <span className="shrink-0">{relativeTime(artifact.created_at)}</span>
                          </div>
                        </div>
                        <Link
                          href={`/artifacts?artifact=${artifact.id}`}
                          className="rounded-[3px] border border-white/[0.08] bg-white/[0.03] px-2.5 py-1.5 text-[11px] font-medium text-zinc-300 transition hover:border-accent-400/30 hover:text-white"
                        >
                          View
                        </Link>
                        <a
                          href={`/api/artifacts/${artifact.id}/download`}
                          className="hidden rounded-[3px] p-1.5 text-zinc-500 transition hover:bg-white/[0.05] hover:text-zinc-200 sm:inline-flex"
                          title="Download deliverable"
                        >
                          <Download className="h-3.5 w-3.5" />
                        </a>
                      </div>
                    ))}
                  </div>
                )}
              </CardContent>
            </Card>
          </div>

          <div className="min-w-0 space-y-5">
            <Card>
              <CardHeader>
                <div>
                  <CardTitle>Recent activity</CardTitle>
                  <p className="mt-1 text-xs text-zinc-500">Persisted task events across your workspace.</p>
                </div>
              </CardHeader>
              <CardContent className="pt-4">
                {loading ? (
                  <div className="space-y-3">
                    <SkeletonBlock className="h-10" />
                    <SkeletonBlock className="h-10" />
                    <SkeletonBlock className="h-10" />
                  </div>
                ) : activity.length === 0 ? (
                  <EmptyState
                    compact
                    icon={<Activity className="h-4 w-4" />}
                    title="No activity yet"
                    description="Events will appear as soon as Orbit starts a task."
                  />
                ) : (
                  <div className="space-y-3.5">
                    {activity.slice(0, 7).map((event) => (
                      <Link
                        key={`${event.seq}-${event.event_id}`}
                        href={`/tasks/${event.task_id}`}
                        className="group flex items-start gap-3"
                      >
                        <EventIcon type={event.event_type} className="mt-0.5 h-6 w-6" />
                        <div className="min-w-0 flex-1">
                          <div className="flex items-baseline justify-between gap-2">
                            <span className="text-xs font-medium text-zinc-200 group-hover:text-white">
                              {eventLabel(event.event_type)}
                            </span>
                            <span className="shrink-0 text-[10px] text-zinc-600">
                              {relativeTime(event.timestamp)}
                            </span>
                          </div>
                          <p className="mt-0.5 line-clamp-2 text-[11px] leading-relaxed text-zinc-500">
                            {eventSummary(event)}
                          </p>
                          <p className="mt-0.5 truncate text-[10px] text-zinc-600">
                            {truncate(event.task_objective, 80)}
                          </p>
                        </div>
                      </Link>
                    ))}
                  </div>
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <div>
                  <CardTitle>Upcoming scheduled work</CardTitle>
                  <p className="mt-1 text-xs text-zinc-500">
                    Durable schedules stored in SQLite and backed by Sprite Automations when configured.
                  </p>
                </div>
                <CalendarClock className="h-4 w-4 text-zinc-600" />
              </CardHeader>
              <CardContent className="pt-4">
                {loading ? (
                  <SkeletonBlock className="h-14" />
                ) : upcoming.length === 0 ? (
                  <EmptyState
                    compact
                    icon={<CalendarClock className="h-4 w-4" />}
                    title="Nothing scheduled"
                    description="Ask Orbit to schedule a reminder or recurring follow-up in an objective."
                  />
                ) : (
                  <div className="space-y-3">
                    {upcoming.map((schedule) => (
                      <div
                        key={schedule.id}
                        data-schedule-id={schedule.id}
                        className="rounded-[3px] border border-white/[0.06] bg-white/[0.02] p-3"
                      >
                        <div className="flex items-start justify-between gap-2">
                          <div className="min-w-0">
                            <div className="truncate text-xs font-medium text-zinc-200">
                              {schedule.name || "Scheduled task"}
                            </div>
                            <p className="mt-0.5 line-clamp-2 text-[11px] leading-relaxed text-zinc-500">
                              {schedule.task_template?.objective || "Scheduled objective"}
                            </p>
                          </div>
                          <Badge
                            className={
                              schedule.enabled
                                ? "border-emerald-400/25 bg-emerald-400/[0.07] text-emerald-300"
                                : "border-white/10 bg-white/[0.03] text-zinc-500"
                            }
                          >
                            {schedule.enabled ? "Active" : "Paused"}
                          </Badge>
                        </div>
                        <div className="mt-2 flex flex-wrap items-center gap-x-2 gap-y-1 text-[11px] text-zinc-500">
                          <span className="font-mono text-zinc-400">
                            {schedule.kind === "once"
                              ? formatDateTimeInTimeZone(schedule.next_run_at, schedule.timezone)
                              : schedule.schedule_expression}
                          </span>
                          <span className="text-zinc-700">·</span>
                          <span>{schedule.timezone}</span>
                          {schedule.next_run_at ? (
                            <>
                              <span className="text-zinc-700">·</span>
                              <span className="text-accent-300/90">{relativeTime(schedule.next_run_at)}</span>
                            </>
                          ) : null}
                        </div>
                        <div className="mt-1.5 flex items-center gap-1.5 text-[10px] text-zinc-600">
                          <span className="h-1 w-1 rounded-full bg-zinc-600" />
                          {schedule.automation_status === "registered"
                            ? "Sprite Automation registered"
                            : schedule.automation_status === "paused"
                              ? "Sprite Automation paused"
                              : schedule.automation_status === "error"
                                ? "Automation registration error · SQLite scheduler active"
                                : "SQLite-backed scheduler active"}
                        </div>
                        <ScheduleActions schedule={schedule} onChanged={() => load()} />
                      </div>
                    ))}
                  </div>
                )}
              </CardContent>
            </Card>
          </div>
        </div>
      </div>
    </div>
  );
}
