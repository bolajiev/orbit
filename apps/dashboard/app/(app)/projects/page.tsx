"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  ArrowRight,
  FolderKanban,
  ListChecks,
  Plus,
  Trash2,
} from "lucide-react";
import { api, errorMessage } from "@/lib/api";
import { formatDateTime, relativeTime } from "@/lib/format";
import type { Project } from "@/lib/types";
import { PageHeader, ErrorBanner } from "@/components/layout/PageHeader";
import { Button, ButtonLink } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { EmptyState } from "@/components/ui/EmptyState";
import { Input, Label, Textarea } from "@/components/ui/Field";
import { Modal } from "@/components/ui/Modal";
import { SkeletonBlock } from "@/components/ui/Spinner";

export default function ProjectsPage() {
  const router = useRouter();
  const [projects, setProjects] = useState<Project[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [createOpen, setCreateOpen] = useState(false);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [formError, setFormError] = useState("");
  const [busy, setBusy] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState<Project | null>(null);
  const [deleteBusy, setDeleteBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      const res = await api.get<{ projects: Project[] }>("/api/projects");
      setProjects(res.projects || []);
      setError("");
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const createProject = async (event: React.FormEvent) => {
    event.preventDefault();
    setFormError("");
    if (!name.trim()) {
      setFormError("Project name is required.");
      return;
    }
    setBusy(true);
    try {
      await api.post("/api/projects", {
        name: name.trim(),
        description: description.trim() || null,
      });
      setName("");
      setDescription("");
      setCreateOpen(false);
      await load();
      router.refresh();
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
      await api.delete(`/api/projects/${deleteTarget.id}`);
      setDeleteTarget(null);
      await load();
      router.refresh();
    } catch (err) {
      setError(errorMessage(err));
      setDeleteTarget(null);
    } finally {
      setDeleteBusy(false);
    }
  };

  return (
    <div>
      <PageHeader
        title="Projects"
        description="Group objectives, memory and deliverables into durable workspaces. Project context is retrieved before planning."
        actions={
          <Button variant="primary" size="sm" onClick={() => setCreateOpen(true)}>
            <Plus className="h-3.5 w-3.5" />
            New project
          </Button>
        }
      />

      {error ? (
        <div className="mb-4">
          <ErrorBanner message={error} onDismiss={() => setError("")} />
        </div>
      ) : null}

      {loading ? (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          <SkeletonBlock className="h-48" />
          <SkeletonBlock className="h-48" />
          <SkeletonBlock className="h-48" />
        </div>
      ) : projects.length === 0 ? (
        <EmptyState
          icon={<FolderKanban className="h-4 w-4" />}
          title="No projects yet"
          description="Create a project to give Orbit durable context such as goals, decisions and reporting preferences."
          action={
            <div className="flex items-center gap-2">
              <ButtonLink href="/overview#composer" variant="secondary" size="sm">
                Give Orbit a goal
              </ButtonLink>
              <Button variant="primary" size="sm" onClick={() => setCreateOpen(true)}>
                <Plus className="h-3.5 w-3.5" />
                New project
              </Button>
            </div>
          }
        />
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {projects.map((project) => (
            <Card key={project.id} className="flex flex-col p-5">
              <div className="flex items-start justify-between gap-3">
                <div className="flex h-9 w-9 items-center justify-center rounded-[3px] border border-accent-400/20 bg-accent-500/[0.08] text-accent-300">
                  <FolderKanban className="h-4 w-4" />
                </div>
                <button
                  type="button"
                  onClick={() => setDeleteTarget(project)}
                  className="rounded-[3px] p-1.5 text-zinc-600 transition hover:bg-rose-500/10 hover:text-rose-300"
                  title="Delete project"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </div>
              <h3 className="mt-3.5 text-[15px] font-semibold tracking-tight text-zinc-100">
                {project.name}
              </h3>
              <p className="mt-1.5 line-clamp-3 min-h-[2.75rem] text-xs leading-relaxed text-zinc-500">
                {project.description || "No description yet."}
              </p>
              <div className="mt-4 flex items-center gap-4 border-t border-white/[0.05] pt-3 text-[11px] text-zinc-500">
                <span className="inline-flex items-center gap-1.5">
                  <ListChecks className="h-3.5 w-3.5 text-zinc-600" />
                  {project.task_count ?? 0} task{project.task_count === 1 ? "" : "s"}
                </span>
                {(project.active_task_count ?? 0) > 0 ? (
                  <span className="inline-flex items-center gap-1.5 text-accent-300/90">
                    <span className="h-1.5 w-1.5 rounded-full bg-accent-400" />
                    {project.active_task_count} active
                  </span>
                ) : null}
                <span className="ml-auto text-zinc-600" title={formatDateTime(project.created_at)}>
                  {relativeTime(project.created_at)}
                </span>
              </div>
              <Link
                href={`/tasks?project=${project.id}`}
                className="mt-3 inline-flex items-center gap-1 text-xs font-medium text-zinc-400 transition hover:text-accent-200"
              >
                View project tasks <ArrowRight className="h-3 w-3" />
              </Link>
            </Card>
          ))}
        </div>
      )}

      <Modal
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        title="New project"
        description="Projects scope memory and task history to a shared context."
      >
        <form onSubmit={createProject} className="space-y-4">
          {formError ? <ErrorBanner message={formError} onDismiss={() => setFormError("")} /> : null}
          <div>
            <Label htmlFor="project-name">Name</Label>
            <Input
              id="project-name"
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="e.g. Robotics market research"
              maxLength={120}
              autoFocus
            />
          </div>
          <div>
            <Label htmlFor="project-description">Description</Label>
            <Textarea
              id="project-description"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Goals, decisions and context Orbit should remember for this project."
              rows={3}
              maxLength={1000}
            />
          </div>
          <div className="flex justify-end gap-2 pt-1">
            <Button type="button" variant="secondary" size="sm" onClick={() => setCreateOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" variant="primary" size="sm" loading={busy}>
              Create project
            </Button>
          </div>
        </form>
      </Modal>

      <Modal
        open={Boolean(deleteTarget)}
        onClose={() => setDeleteTarget(null)}
        title="Delete project?"
        description="Tasks and memory linked to this project are kept, but they will no longer be associated with the project."
      >
        <div className="space-y-4">
          <p className="text-xs leading-relaxed text-zinc-400">
            Delete <span className="font-medium text-zinc-200">{deleteTarget?.name}</span>? This
            cannot be undone.
          </p>
          <div className="flex justify-end gap-2">
            <Button variant="secondary" size="sm" onClick={() => setDeleteTarget(null)}>
              Cancel
            </Button>
            <Button variant="danger" size="sm" onClick={confirmDelete} loading={deleteBusy}>
              <Trash2 className="h-3.5 w-3.5" />
              Delete project
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
