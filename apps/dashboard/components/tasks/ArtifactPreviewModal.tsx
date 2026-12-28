"use client";

import { useEffect, useState } from "react";
import { Download, FileText } from "lucide-react";
import { errorMessage } from "@/lib/api";
import { formatBytes, formatDateTime } from "@/lib/format";
import type { Artifact } from "@/lib/types";
import { Modal } from "@/components/ui/Modal";
import { MarkdownView } from "@/components/ui/MarkdownView";
import { Spinner } from "@/components/ui/Spinner";
import { ErrorBanner } from "@/components/layout/PageHeader";

export function ArtifactPreviewModal({
  artifact,
  onClose,
}: {
  artifact: Artifact | null;
  onClose: () => void;
}) {
  const [content, setContent] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!artifact) return;
    let cancelled = false;
    setContent("");
    setError("");
    setLoading(true);
    (async () => {
      try {
        const res = await fetch(`/api/artifacts/${artifact.id}/download`, {
          credentials: "include",
          cache: "no-store",
        });
        if (!res.ok) {
          let message = `Could not load artifact (${res.status})`;
          try {
            const data = await res.json();
            if (data?.message) message = data.message;
          } catch {
            /* non-JSON error */
          }
          throw new Error(message);
        }
        const text = await res.text();
        if (!cancelled) setContent(text);
      } catch (err) {
        if (!cancelled) setError(errorMessage(err));
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [artifact]);

  return (
    <Modal
      open={Boolean(artifact)}
      onClose={onClose}
      wide
      title={artifact?.title || artifact?.filename || "Deliverable"}
      description={
        artifact
          ? `${artifact.filename} · ${formatBytes(artifact.size_bytes)} · ${formatDateTime(artifact.created_at)}`
          : undefined
      }
    >
      {error ? <ErrorBanner message={error} /> : null}
      {loading ? (
        <div className="flex items-center justify-center gap-2 py-16 text-sm text-zinc-500">
          <Spinner /> Loading report…
        </div>
      ) : content ? (
        <div className="max-h-[70vh] overflow-y-auto rounded-[3px] border border-white/[0.06] bg-ink-950/60 px-5 py-4">
          <MarkdownView content={content} />
        </div>
      ) : null}
      {artifact && !loading ? (
        <div className="mt-4 flex items-center justify-between gap-3 border-t border-white/[0.06] pt-4">
          <div className="flex items-center gap-2 text-[11px] text-zinc-500">
            <FileText className="h-3.5 w-3.5" />
            {artifact.mime_type}
          </div>
          <a
            href={`/api/artifacts/${artifact.id}/download`}
            className="inline-flex h-8 items-center gap-1.5 rounded-[3px] border border-white/10 bg-white/[0.04] px-3 text-xs font-medium text-zinc-200 transition hover:bg-white/[0.08]"
          >
            <Download className="h-3.5 w-3.5" />
            Download Markdown
          </a>
        </div>
      ) : null}
    </Modal>
  );
}
