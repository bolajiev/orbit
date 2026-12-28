"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { ChevronRight, ListChecks, Plus, Search, SlidersHorizontal } from "lucide-react";
import { api, errorMessage } from "@/lib/api";
import { cn, relativeTime, taskStatusMeta, truncate } from "@/lib/format";
import type { Project, TaskSummary } from "@/lib/types";
import { PageHeader, ErrorBanner } from "@/components/layout/PageHeader";
import { ButtonLink } from "@/components/ui/Button";
import { Badge, Dot } from "@/components/ui/Badge";
import { Input, Select } from "@/components/ui/Field";
import { EmptyState } from "@/components/ui/EmptyState";
import { SkeletonBlock } from "@/components/ui/Spinner";

const STATUS_OPTIONS = [
  { value: "", label: "All" },
  { value: "queued", label: "Queued" },
  { value: "planning", label: "Planning" },
  { value: "running", label: "Running" },
  { value: "awaiting_approval", label: "Awaiting approval" },
  { value: "retrying", label: "Retrying" },
  { value: "completed", label: "Completed" },
  { value: "failed", label: "Failed" },
  { value: "cancelled", label: "Cancelled" },
];

export default function TasksPage() {
  const [tasks, setTasks] = useState<TaskSummary[]>([]);
  const [total, setTotal] = useState(0);
  const [projects, setProjects] = useState<Project[]>([]);
  const [status, setStatus] = useState("");
  const [projectId, setProjectId] = useState("");
  const [searchInput, setSearchInput] = useState("");
  const [query, setQuery] = useState("");
  const [sort, setSort] = useState("created_desc");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    if (typeof window !== "undefined") {
      const params = new URLSearchParams(window.location.search);
      const p = params.get("project");
      if (p) setProjectId(p);
      const s = params.get("status");
      if (s && STATUS_OPTIONS.some((o) => o.value === s)) setStatus(s);
    }
    api
      .get<{ projects: Project[] }>("/api/projects")
      .then((res) => setProjects(res.projects || []))
      .catch(() => {});
  }, []);

  useEffect(() => {
    const timer = setTimeout(() => setQuery(searchInput.trim()), 250);
    return () => clearTimeout(timer);
  }, [searchInput]);

  const load = useCallback(async () => {
    try {
      const params = new URLSearchParams();
      params.set("limit", "100");
      params.set("sort", sort);
      if (status) params.set("status", status);
      if (projectId) params.set("project_id", projectId);
      if (query) params.set("q", query);
      const res = await api.get<{ tasks: TaskSummary[]; total: number }>(
        `/api/tasks?${params.toString()}`,
      );
      setTasks(res.tasks || []);
      setTotal(res.total || 0);
      setError("");
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [status, projectId, query, sort]);

  useEffect(() => {
    setLoading(true);
    load();
    const timer = setInterval(load, 5000);
    return () => clearInterval(timer);
  }, [load]);

  const hasFilters = Boolean(status || projectId || query);
  const clearFilters = () => {
    setStatus("");
    setProjectId("");
    setSearchInput("");
    setQuery("");
    setSort("created_desc");
  };

  const projectName = useMemo(
    () => projects.find((p) => p.id === projectId)?.name,
    [projects, projectId],
  );

  return (
    <div>
      <PageHeader
        title="Tasks"
        description={
          loading
            ? "Loading your objectives and agent runs."
            : `${total} task${total === 1 ? "" : "s"} in your workspace${projectName ? ` · ${projectName}` : ""}.`
        }
        actions={
          <ButtonLink href="/overview#composer" variant="primary" size="sm">
            <Plus className="h-3.5 w-3.5" />
            New task
          </ButtonLink>
        }
      />

      <div className="orbit-card mb-4 p-3.5">
        <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          <div className="flex flex-wrap items-center gap-1.5">
            {STATUS_OPTIONS.map((option) => (
              <button
                key={option.value || "all"}
                type="button"
                onClick={() => setStatus(option.value)}
                className={cn(
                  "rounded-[3px] border px-2.5 py-1.5 text-[11px] font-medium transition",
                  status === option.value
                    ? "border-accent-400/35 bg-accent-500/[0.14] text-accent-100"
                    : "border-white/[0.06] bg-white/[0.02] text-zinc-500 hover:border-white/10 hover:text-zinc-200",
                )}
              >
                {option.label}
              </button>
            ))}
          </div>
          <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
            <div className="relative min-w-[190px]">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-zinc-500" />
              <Input
                value={searchInput}
                onChange={(e) => setSearchInput(e.target.value)}
                placeholder="Search objectives…"
                className="h-8 pl-8 text-xs"
                aria-label="Search tasks"
              />
            </div>
            <div className="relative">
              <SlidersHorizontal className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-zinc-500" />
              <Select
                value={projectId}
                onChange={(e) => setProjectId(e.target.value)}
                className="h-8 min-w-[140px] pl-8 text-xs"
                aria-label="Filter by project"
              >
                <option value="">All projects</option>
                {projects.map((project) => (
                  <option key={project.id} value={project.id}>
                    {project.name}
                  </option>
                ))}
              </Select>
            </div>
            <Select
              value={sort}
              onChange={(e) => setSort(e.target.value)}
              className="h-8 w-auto text-xs"
              aria-label="Sort tasks"
            >
              <option value="created_desc">Newest first</option>
              <option value="created_asc">Oldest first</option>
              <option value="updated_desc">Recently updated</option>
            </Select>
          </div>
        </div>
      </div>

      {error ? (
        <div className="mb-4">
          <ErrorBanner message={error} onDismiss={() => setError("")} />
        </div>
      ) : null}

      <div className="orbit-card overflow-hidden">
        <div className="hidden grid-cols-[minmax(0,1fr)_150px_110px_150px_120px_28px] items-center gap-3 border-b border-white/[0.06] px-4 py-2.5 text-[10px] font-semibold uppercase tracking-[0.12em] text-zinc-600 md:grid">
          <span>Objective</span>
          <span>Status</span>
          <span>Progress</span>
          <span>Project</span>
          <span>Created</span>
          <span />
        </div>
        {loading && tasks.length === 0 ? (
          <div className="space-y-2 p-4">
            <SkeletonBlock className="h-14" />
            <SkeletonBlock className="h-14" />
            <SkeletonBlock className="h-14" />
          </div>
        ) : tasks.length === 0 ? (
          <div className="p-5">
            <EmptyState
              icon={<ListChecks className="h-4 w-4" />}
              title={hasFilters ? "No tasks match these filters" : "No tasks yet"}
              description={
                hasFilters
                  ? "Try clearing filters or searching for a different objective."
                  : "Submit an objective and Orbit will plan, execute and persist every step here."
              }
              action={
                hasFilters ? (
                  <button
                    type="button"
                    onClick={clearFilters}
                    className="rounded-[3px] border border-white/10 bg-white/[0.04] px-3 py-1.5 text-xs font-medium text-zinc-200 transition hover:bg-white/[0.08]"
                  >
                    Clear filters
                  </button>
                ) : (
                  <ButtonLink href="/overview#composer" variant="primary" size="sm">
                    <Plus className="h-3.5 w-3.5" />
                    Give Orbit a goal
                  </ButtonLink>
                )
              }
            />
          </div>
        ) : (
          <div className="divide-y divide-white/[0.05]">
            {tasks.map((task) => {
              const meta = taskStatusMeta(task.status);
              const steps = task.step_count || 0;
              const done = task.completed_steps || 0;
              return (
                <Link
                  key={task.id}
                  href={`/tasks/${task.id}`}
                  className="group grid grid-cols-1 items-center gap-2 px-4 py-3.5 transition hover:bg-white/[0.025] md:grid-cols-[minmax(0,1fr)_150px_110px_150px_120px_28px] md:gap-3"
                >
                  <div className="min-w-0">
                    <div className="line-clamp-2 text-[13px] font-medium leading-snug text-zinc-200 transition group-hover:text-white">
                      {task.objective}
                    </div>
                    <div className="mt-1 flex flex-wrap items-center gap-2 text-[11px] text-zinc-600">
                      <span className="font-mono">{task.id}</span>
                      <span>·</span>
                      <span>{task.execution_mode}</span>
                      {task.error_code ? (
                        <>
                          <span>·</span>
                          <span className="text-rose-400/90">{task.error_code}</span>
                        </>
                      ) : null}
                    </div>
                  </div>
                  <div>
                    <Badge className={meta.badge}>
                      <Dot className={meta.dot} pulse={task.status === "running"} />
                      {meta.label}
                    </Badge>
                  </div>
                  <div className="text-[11px] text-zinc-500">
                    {steps > 0 ? (
                      <span className="font-mono">
                        {done}/{steps} steps
                      </span>
                    ) : (
                      <span className="text-zinc-600">—</span>
                    )}
                  </div>
                  <div className="truncate text-xs text-zinc-500">
                    {task.project_name || <span className="text-zinc-600">No project</span>}
                  </div>
                  <div className="text-[11px] text-zinc-500" title={task.created_at}>
                    {relativeTime(task.created_at)}
                  </div>
                  <ChevronRight className="hidden h-4 w-4 text-zinc-600 transition group-hover:translate-x-0.5 group-hover:text-accent-300 md:block" />
                </Link>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}
