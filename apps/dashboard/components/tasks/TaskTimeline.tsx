"use client";

import { useMemo, useState } from "react";
import { ListTree } from "lucide-react";
import type { TaskEvent } from "@/lib/types";
import { cn, eventLabel, eventSummary, formatDateTime, formatDateTimeFull, relativeTime } from "@/lib/format";
import { EventIcon } from "@/components/activity/EventIcon";
import { SkeletonBlock } from "@/components/ui/Spinner";
import { EmptyState } from "@/components/ui/EmptyState";

export function TaskTimeline({
  events,
  loading,
  connected,
  terminal,
}: {
  events: TaskEvent[];
  loading?: boolean;
  connected?: boolean;
  terminal?: boolean;
}) {
  const [expanded, setExpanded] = useState<Set<number>>(new Set());
  const ordered = useMemo(() => [...events].sort((a, b) => a.seq - b.seq), [events]);

  const toggle = (seq: number) => {
    setExpanded((prev) => {
      const next = new Set(prev);
      if (next.has(seq)) next.delete(seq);
      else next.add(seq);
      return next;
    });
  };

  return (
    <div>
      <div className="flex items-center justify-between gap-3 border-b border-white/[0.06] px-5 py-4">
        <div>
          <h2 className="font-wide text-[13px] font-bold uppercase tracking-[0.04em] text-bone-50">Execution timeline</h2>
          <p className="mt-0.5 text-xs text-zinc-500">
            Persisted task events — real step execution, tool activity and approvals.
          </p>
        </div>
        <div className="flex items-center gap-2 text-[11px]">
          {terminal ? (
            <span className="inline-flex items-center gap-1.5 rounded-full border border-white/[0.07] bg-white/[0.025] px-2 py-1 text-zinc-400">
              <span className="h-1.5 w-1.5 rounded-full bg-zinc-500" />
              {ordered.length} events · synced
            </span>
          ) : (
            <span
              className={cn(
                "inline-flex items-center gap-1.5 rounded-full border px-2 py-1",
                connected
                  ? "border-emerald-400/20 bg-emerald-400/[0.06] text-emerald-300"
                  : "border-amber-400/20 bg-amber-400/[0.06] text-amber-300",
              )}
            >
              <span className="relative flex h-1.5 w-1.5">
                {connected ? (
                  <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-emerald-400 opacity-50" />
                ) : null}
                <span
                  className={cn(
                    "relative inline-flex h-1.5 w-1.5 rounded-full",
                    connected ? "bg-emerald-400" : "bg-amber-400",
                  )}
                />
              </span>
              {connected ? "Live stream" : "Reconnecting"}
            </span>
          )}
        </div>
      </div>
      <div className="p-5">
        {loading && ordered.length === 0 ? (
          <div className="space-y-4">
            <SkeletonBlock className="h-12" />
            <SkeletonBlock className="h-12" />
            <SkeletonBlock className="h-12" />
          </div>
        ) : ordered.length === 0 ? (
          <EmptyState
            compact
            icon={<ListTree className="h-4 w-4" />}
            title="Waiting for the first event"
            description="Orbit records planning, step execution and tool calls here as they happen."
          />
        ) : (
          <ol className="relative space-y-0">
            {ordered.map((event, index) => {
              const isLast = index === ordered.length - 1;
              const payload = event.payload || {};
              const payloadKeys = Object.keys(payload);
              const expandedNow = expanded.has(event.seq);
              const showDetails = payloadKeys.length > 2;
              const timestamp = event.created_at || event.timestamp || "";
              return (
                <li key={event.seq} className="relative flex gap-3.5 pb-5 last:pb-0 animate-fade-in">
                  {!isLast ? (
                    <span
                      className="absolute left-[13px] top-7 h-[calc(100%-20px)] w-px bg-white/[0.07]"
                      aria-hidden="true"
                    />
                  ) : null}
                  <EventIcon type={event.event_type} className="relative z-10 mt-0.5" />
                  <div className="min-w-0 flex-1 pt-0.5">
                    <div className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1">
                      <span className="text-[13px] font-medium text-zinc-100">
                        {eventLabel(event.event_type)}
                      </span>
                      <span
                        className="shrink-0 font-mono text-[10px] text-zinc-600"
                        title={formatDateTimeFull(timestamp)}
                      >
                        {relativeTime(timestamp)}
                        <span className="ml-2 hidden text-zinc-700 sm:inline">
                          {formatDateTime(timestamp)}
                        </span>
                      </span>
                    </div>
                    <p className="mt-1 break-words text-xs leading-relaxed text-zinc-400">
                      {eventSummary(event)}
                    </p>
                    {event.event_type === "task.tool.completed" && payload.tool ? (
                      <div className="mt-2 flex flex-wrap items-center gap-1.5">
                        <span className="rounded border border-white/[0.07] bg-white/[0.03] px-1.5 py-0.5 font-mono text-[10px] text-zinc-400">
                          {payload.tool}
                        </span>
                        {payload.connector ? (
                          <span className="rounded border border-accent-400/20 bg-accent-500/[0.08] px-1.5 py-0.5 text-[10px] text-accent-200">
                            {payload.connector} · Sprites gateway
                          </span>
                        ) : null}
                        {payload.upstream_status ? (
                          <span className="rounded border border-emerald-400/20 bg-emerald-400/[0.06] px-1.5 py-0.5 font-mono text-[10px] text-emerald-300">
                            HTTP {payload.upstream_status}
                          </span>
                        ) : null}
                        {payload.duration_ms !== undefined ? (
                          <span className="font-mono text-[10px] text-zinc-600">
                            {payload.duration_ms}ms
                          </span>
                        ) : null}
                      </div>
                    ) : null}
                    {showDetails ? (
                      <div className="mt-1.5">
                        <button
                          type="button"
                          onClick={() => toggle(event.seq)}
                          className="text-[10px] font-medium uppercase tracking-[0.08em] text-zinc-600 transition hover:text-zinc-400"
                        >
                          {expandedNow ? "Hide payload" : "Inspect payload"}
                        </button>
                        {expandedNow ? (
                          <pre className="orbit-json mt-1.5 max-h-72 overflow-y-auto">
                            {JSON.stringify(payload, null, 2)}
                          </pre>
                        ) : null}
                      </div>
                    ) : null}
                  </div>
                </li>
              );
            })}
          </ol>
        )}
      </div>
    </div>
  );
}
