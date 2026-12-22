"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { Download, Eye, FileText, FolderOpen } from "lucide-react";
import { api, errorMessage } from "@/lib/api";
import { formatBytes, formatDateTime, relativeTime, truncate } from "@/lib/format";
import type { Artifact } from "@/lib/types";
import { PageHeader, ErrorBanner } from "@/components/layout/PageHeader";
import { Button, ButtonLink } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { EmptyState } from "@/components/ui/EmptyState";
import { SkeletonBlock } from "@/components/ui/Spinner";
import { ArtifactPreviewModal } from "@/components/tasks/ArtifactPreviewModal";

export default function ArtifactsPage() {
  const [artifacts, setArtifacts] = useState<Artifact[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [preview, setPreview] = useState<Artifact | null>(null);
  const [attemptedDeepLink, setAttemptedDeepLink] = useState(false);

  const load = useCallback(async () => {
    try {
      const res = await api.get<{ artifacts: Artifact[] }>("/api/artifacts?limit=200");
      setArtifacts(res.artifacts || []);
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

  useEffect(() => {
    if (loading || attemptedDeepLink || artifacts.length === 0) return;
    setAttemptedDeepLink(true);
    const params = new URLSearchParams(window.location.search);
    const id = params.get("artifact");
    if (id) {
      const found = artifacts.find((a) => a.id === id);
      if (found) setPreview(found);
    }
  }, [loading, attemptedDeepLink, artifacts]);

  return (
    <div>
      <PageHeader
        title="Deliverables"
        description="Markdown reports saved on Orbit's durable filesystem with artifact metadata persisted in SQLite."
        actions={
          <ButtonLink href="/overview#composer" variant="primary" size="sm">
            Create a deliverable
          </ButtonLink>
        }
      />

      {error ? (
        <div className="mb-4">
          <ErrorBanner message={error} onDismiss={() => setError("")} />
        </div>
      ) : null}

      {loading ? (
        <div className="space-y-3">
          <SkeletonBlock className="h-24" />
          <SkeletonBlock className="h-24" />
        </div>
      ) : artifacts.length === 0 ? (
        <EmptyState
          icon={<FolderOpen className="h-4 w-4" />}
          title="No deliverables yet"
          description="Completed research and reporting tasks save their Markdown reports here — stored durably and available for authenticated download."
          action={
            <ButtonLink href="/overview#composer" variant="primary" size="sm">
              Give Orbit a goal
            </ButtonLink>
          }
        />
      ) : (
        <div className="space-y-3">
          {artifacts.map((artifact) => (
            <Card key={artifact.id} className="p-4 sm:p-5">
              <div className="flex flex-col gap-4 sm:flex-row sm:items-center">
                <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-[4px] border border-accent-400/20 bg-accent-500/[0.08] text-accent-300">
                  <FileText className="h-5 w-5" />
                </div>
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <h3 className="truncate text-sm font-semibold text-zinc-100">
                      {artifact.title || artifact.filename}
                    </h3>
                    <span className="orbit-chip font-mono text-[10px]">
                      {artifact.mime_type}
                    </span>
                    <span className="orbit-chip">{formatBytes(artifact.size_bytes)}</span>
                  </div>
                  <div className="mt-1 truncate font-mono text-[11px] text-zinc-500">
                    {artifact.filename}
                  </div>
                  <div className="mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] text-zinc-500">
                    {artifact.task_id ? (
                      <Link
                        href={`/tasks/${artifact.task_id}`}
                        className="inline-flex min-w-0 items-center gap-1 text-zinc-400 transition hover:text-accent-200"
                      >
                        <span className="shrink-0">Task</span>
                        <span className="truncate text-zinc-500">
                          {truncate(artifact.task_objective || artifact.task_id, 90)}
                        </span>
                      </Link>
                    ) : null}
                    <span className="text-zinc-700">·</span>
                    <span title={formatDateTime(artifact.created_at)}>
                      {relativeTime(artifact.created_at)}
                    </span>
                  </div>
                </div>
                <div className="flex shrink-0 items-center gap-2">
                  <Button variant="secondary" size="sm" onClick={() => setPreview(artifact)}>
                    <Eye className="h-3.5 w-3.5" />
                    View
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
            </Card>
          ))}
        </div>
      )}

      <ArtifactPreviewModal artifact={preview} onClose={() => setPreview(null)} />
    </div>
  );
}
