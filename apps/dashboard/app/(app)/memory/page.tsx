"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import {
  BrainCircuit,
  Plus,
  Search,
  ShieldCheck,
  Trash2,
} from "lucide-react";
import { api, errorMessage } from "@/lib/api";
import {
  cn,
  formatDateTime,
  memoryTypeMeta,
  relativeTime,
  truncate,
} from "@/lib/format";
import type { MemoryItem, Project } from "@/lib/types";
import { PageHeader, ErrorBanner } from "@/components/layout/PageHeader";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { EmptyState } from "@/components/ui/EmptyState";
import { Input, Label, Select, Textarea } from "@/components/ui/Field";
import { Modal } from "@/components/ui/Modal";
import { SkeletonBlock } from "@/components/ui/Spinner";

const TYPE_TABS = [
  { value: "", label: "All" },
  { value: "long_term", label: "Long-term" },
  { value: "episodic", label: "Episodic" },
  { value: "working", label: "Working" },
];

export default function MemoryPage() {
  const [memories, setMemories] = useState<MemoryItem[]>([]);
  const [projects, setProjects] = useState<Project[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [query, setQuery] = useState("");
  const [debouncedQuery, setDebouncedQuery] = useState("");
  const [typeFilter, setTypeFilter] = useState("");
  const [projectFilter, setProjectFilter] = useState("");

  const [addOpen, setAddOpen] = useState(false);
  const [content, setContent] = useState("");
  const [projectId, setProjectId] = useState("");
  const [formError, setFormError] = useState("");
  const [busy, setBusy] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState<MemoryItem | null>(null);
  const [deleteBusy, setDeleteBusy] = useState(false);
  const firstLoad = useRef(true);

  useEffect(() => {
    const timer = setTimeout(() => setDebouncedQuery(query.trim()), 300);
    return () => clearTimeout(timer);
  }, [query]);

  useEffect(() => {
    api
      .get<{ projects: Project[] }>("/api/projects")
      .then((res) => setProjects(res.projects || []))
      .catch(() => {});
  }, []);

  const load = useCallback(async () => {
    try {
      const params = new URLSearchParams();
      if (debouncedQuery) params.set("q", debouncedQuery);
      if (typeFilter) params.set("memory_type", typeFilter);
      if (projectFilter) params.set("project_id", projectFilter);
      params.set("limit", "200");
      const res = await api.get<{ memories: MemoryItem[] }>(`/api/memory?${params.toString()}`);
      setMemories(res.memories || []);
      setError("");
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setLoading(false);
      firstLoad.current = false;
    }
  }, [debouncedQuery, typeFilter, projectFilter]);

  useEffect(() => {
    if (!firstLoad.current) setLoading(true);
    load();
  }, [load]);

  const addMemory = async (event: React.FormEvent) => {
    event.preventDefault();
    setFormError("");
    if (content.trim().length < 3) {
      setFormError("Write at least a few words for Orbit to remember.");
      return;
    }
    setBusy(true);
    try {
      await api.post("/api/memory", {
        content: content.trim(),
        project_id: projectId || null,
      });
      setContent("");
      setProjectId("");
      setAddOpen(false);
      await load();
    } catch (err) {
      setFormError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const confirmDelete = async () => {
    if (!deleteTarget) return;
    setDeleteBusy(true);
    try {
      await api.delete(`/api/memory/${deleteTarget.id}`);
      setDeleteTarget(null);
      await load();
    } catch (err) {
      setError(errorMessage(err));
      setDeleteTarget(null);
    } finally {
      setDeleteBusy(false);
    }
  };

  const hasFilters = Boolean(debouncedQuery || typeFilter || projectFilter);
  const clearFilters = () => {
    setQuery("");
    setDebouncedQuery("");
    setTypeFilter("");
    setProjectFilter("");
  };

  const counts = useMemo(() => {
    const result: Record<string, number> = {};
    for (const m of memories) result[m.memory_type] = (result[m.memory_type] || 0) + 1;
    return result;
  }, [memories]);

  return (
    <div>
      <PageHeader
        title="Memory"
        description="Inspect, search and delete what Orbit remembers. Only user-approved preferences, project context and task episodes are stored — never raw conversations or credentials."
        actions={
          <Button variant="primary" size="sm" onClick={() => setAddOpen(true)}>
            <Plus className="h-3.5 w-3.5" />
            Add memory
          </Button>
        }
      />

      <div className="orbit-card mb-4 p-3.5">
        <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          <div className="flex flex-wrap items-center gap-1.5">
            {TYPE_TABS.map((tab) => (
              <button
                key={tab.value || "all"}
                type="button"
                onClick={() => setTypeFilter(tab.value)}
                className={cn(
                  "inline-flex items-center gap-1.5 rounded-[3px] border px-2.5 py-1.5 text-[11px] font-medium transition",
                  typeFilter === tab.value
                    ? "border-accent-400/35 bg-accent-500/[0.14] text-accent-100"
                    : "border-white/[0.06] bg-white/[0.02] text-zinc-500 hover:border-white/10 hover:text-zinc-200",
                )}
              >
                {tab.label}
                {tab.value && typeFilter === tab.value ? (
                  <span className="rounded bg-white/[0.06] px-1 font-mono text-[10px] text-zinc-300">
                    {counts[tab.value] || 0}
                  </span>
                ) : null}
              </button>
            ))}
          </div>
          <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
            <div className="relative min-w-[200px]">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-zinc-500" />
              <Input
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Search memories (full-text)…"
                className="h-8 pl-8 text-xs"
                aria-label="Search memories"
              />
            </div>
            <Select
              value={projectFilter}
              onChange={(e) => setProjectFilter(e.target.value)}
              className="h-8 min-w-[150px] text-xs"
              aria-label="Filter by project"
            >
              <option value="">All projects</option>
              {projects.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </Select>
          </div>
        </div>
      </div>

      {error ? (
        <div className="mb-4">
          <ErrorBanner message={error} onDismiss={() => setError("")} />
        </div>
      ) : null}

      {loading ? (
        <div className="space-y-3">
          <SkeletonBlock className="h-28" />
          <SkeletonBlock className="h-28" />
        </div>
      ) : memories.length === 0 ? (
        <EmptyState
          icon={<BrainCircuit className="h-4 w-4" />}
          title={hasFilters ? "No memories match your search" : "No memories stored yet"}
          description={
            hasFilters
              ? "Try a different keyword, memory type or project."
              : "Add a preference or project fact, or complete a task — Orbit records a concise episodic summary after each run."
          }
          action={
            hasFilters ? (
              <Button variant="secondary" size="sm" onClick={clearFilters}>
                Clear filters
              </Button>
            ) : (
              <Button variant="primary" size="sm" onClick={() => setAddOpen(true)}>
                <Plus className="h-3.5 w-3.5" />
                Add memory
              </Button>
            )
          }
        />
      ) : (
        <div className="space-y-3">
          {memories.map((memory) => {
            const meta = memoryTypeMeta(memory.memory_type);
            return (
              <Card key={memory.id} className="p-4 sm:p-5">
                <div className="flex items-start justify-between gap-3">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge className={meta.badge}>{meta.label}</Badge>
                    {memory.project_name ? (
                      <Link
                        href={`/tasks?project=${memory.project_id}`}
                        className="orbit-chip transition hover:border-accent-400/30 hover:text-accent-200"
                      >
                        {memory.project_name}
                      </Link>
                    ) : (
                      <span className="orbit-chip">User-level</span>
                    )}
                    <span className="font-mono text-[10px] text-zinc-600">{memory.id}</span>
                  </div>
                  <div className="flex shrink-0 items-center gap-2">
                    <span
                      className="hidden text-[11px] text-zinc-600 sm:inline"
                      title={formatDateTime(memory.created_at)}
                    >
                      {relativeTime(memory.created_at)}
                    </span>
                    <button
                      type="button"
                      onClick={() => setDeleteTarget(memory)}
                      className="rounded-[3px] p-1.5 text-zinc-600 transition hover:bg-rose-500/10 hover:text-rose-300"
                      title="Delete memory"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </div>
                <p className="mt-3 whitespace-pre-wrap break-words text-[13px] leading-relaxed text-zinc-300">
                  {memory.content}
                </p>
                <div className="mt-3 flex flex-wrap items-center gap-x-3 gap-y-1 border-t border-white/[0.05] pt-2.5 text-[11px] text-zinc-500">
                  <span>Created {formatDateTime(memory.created_at)}</span>
                  {memory.expires_at ? (
                    <>
                      <span className="text-zinc-700">·</span>
                      <span>Expires {formatDateTime(memory.expires_at)}</span>
                    </>
                  ) : null}
                  {memory.source_task_id ? (
                    <>
                      <span className="text-zinc-700">·</span>
                      <Link
                        href={`/tasks/${memory.source_task_id}`}
                        className="inline-flex min-w-0 items-center gap-1 text-zinc-400 transition hover:text-accent-200"
                      >
                        <span className="shrink-0">Source task</span>
                        <span className="truncate text-zinc-600">
                          {truncate(
                            memory.source_task_objective || memory.source_task_id,
                            70,
                          )}
                        </span>
                      </Link>
                    </>
                  ) : null}
                </div>
              </Card>
            );
          })}
        </div>
      )}

      <Modal
        open={addOpen}
        onClose={() => setAddOpen(false)}
        title="Add memory"
        description="User-approved durable context. Secrets and credentials are rejected."
      >
        <form onSubmit={addMemory} className="space-y-4">
          {formError ? <ErrorBanner message={formError} onDismiss={() => setFormError("")} /> : null}
          <div>
            <Label htmlFor="memory-content">What should Orbit remember?</Label>
            <Textarea
              id="memory-content"
              value={content}
              onChange={(e) => setContent(e.target.value)}
              rows={4}
              maxLength={4000}
              placeholder="e.g. Prefer concise reports that cite sources with retrieval timestamps and never estimate unpublished pricing."
              autoFocus
            />
          </div>
          <div>
            <Label htmlFor="memory-project">Scope</Label>
            <Select
              id="memory-project"
              value={projectId}
              onChange={(e) => setProjectId(e.target.value)}
            >
              <option value="">User-level (applies across projects)</option>
              {projects.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </Select>
          </div>
          <div className="flex items-start gap-2 rounded-[3px] border border-emerald-400/15 bg-emerald-400/[0.04] px-3 py-2 text-[11px] leading-relaxed text-emerald-200/80">
            <ShieldCheck className="mt-0.5 h-3.5 w-3.5 shrink-0" />
            Never save passwords, API keys or tokens. Orbit rejects patterns that look like credentials.
          </div>
          <div className="flex justify-end gap-2 pt-1">
            <Button type="button" variant="secondary" size="sm" onClick={() => setAddOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" variant="primary" size="sm" loading={busy}>
              Save memory
            </Button>
          </div>
        </form>
      </Modal>

      <Modal
        open={Boolean(deleteTarget)}
        onClose={() => setDeleteTarget(null)}
        title="Delete memory?"
        description="Orbit will no longer retrieve this memory before planning."
      >
        <div className="space-y-4">
          <p className="line-clamp-4 rounded-[3px] border border-white/[0.06] bg-white/[0.02] p-3 text-xs leading-relaxed text-zinc-400">
            {deleteTarget?.content}
          </p>
          <div className="flex justify-end gap-2">
            <Button variant="secondary" size="sm" onClick={() => setDeleteTarget(null)}>
              Cancel
            </Button>
            <Button variant="danger" size="sm" onClick={confirmDelete} loading={deleteBusy}>
              <Trash2 className="h-3.5 w-3.5" />
              Delete memory
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
