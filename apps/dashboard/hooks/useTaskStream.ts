"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { api } from "@/lib/api";
import type { TaskEvent, TaskEventEnvelope } from "@/lib/types";

const KNOWN_EVENTS = [
  "task.created",
  "task.planning.started",
  "task.plan.created",
  "task.step.started",
  "task.tool.called",
  "task.tool.completed",
  "task.tool.failed",
  "task.approval.required",
  "task.approval.resolved",
  "task.step.completed",
  "task.step.failed",
  "task.step.cancelled",
  "task.retry.started",
  "task.completed",
  "task.failed",
  "task.cancelled",
  "task.recovery.detected",
  "task.recovery.resumed",
];

export function useTaskStream(
  taskId: string,
  onEvent?: (event: TaskEventEnvelope) => void,
) {
  const [events, setEvents] = useState<TaskEvent[]>([]);
  const [connected, setConnected] = useState(false);
  const [loaded, setLoaded] = useState(false);
  const onEventRef = useRef(onEvent);
  onEventRef.current = onEvent;

  const mergeEvents = useCallback((incoming: TaskEvent[]) => {
    if (!incoming.length) return;
    setEvents((prev) => {
      const map = new Map<number, TaskEvent>();
      for (const ev of prev) map.set(ev.seq, ev);
      for (const ev of incoming) {
        if (!map.has(ev.seq)) map.set(ev.seq, ev);
      }
      return Array.from(map.values()).sort((a, b) => a.seq - b.seq);
    });
  }, []);

  useEffect(() => {
    let cancelled = false;
    let source: EventSource | null = null;
    setEvents([]);
    setLoaded(false);
    setConnected(false);

    const handleEnvelope = (data: TaskEventEnvelope) => {
      const event: TaskEvent = {
        seq: data.seq,
        id: data.event_id,
        event_id: data.event_id,
        task_id: data.task_id,
        event_type: data.event_type,
        timestamp: data.timestamp,
        created_at: data.timestamp,
        payload: data.payload || {},
      };
      mergeEvents([event]);
      onEventRef.current?.(data);
    };

    const openStream = (after: number) => {
      if (cancelled) return;
      source = new EventSource(
        `/api/tasks/${encodeURIComponent(taskId)}/events?after=${after}`,
      );
      source.onopen = () => {
        if (!cancelled) setConnected(true);
      };
      source.onerror = () => {
        if (!cancelled) setConnected(false);
      };
      const listener = (eventType: string) => (message: Event) => {
        const data = (message as MessageEvent).data;
        if (!data) return;
        try {
          handleEnvelope(JSON.parse(data) as TaskEventEnvelope);
        } catch {
          /* ignore malformed frame */
        }
      };
      for (const type of KNOWN_EVENTS) {
        source.addEventListener(type, listener(type));
      }
      source.addEventListener("stream.end", () => {
        if (!cancelled) setConnected(false);
        source?.close();
      });
    };

    const boot = async () => {
      let cursor = 0;
      try {
        const history = await api.get<{ events: TaskEvent[]; latest_seq: number }>(
          `/api/tasks/${encodeURIComponent(taskId)}/events/history?after=0&limit=1000`,
        );
        if (cancelled) return;
        mergeEvents(history.events || []);
        cursor = history.latest_seq || 0;
      } catch {
        /* stream may still work; fall back to polling in the page */
      }
      if (cancelled) return;
      setLoaded(true);
      openStream(cursor);
    };
    boot();

    return () => {
      cancelled = true;
      source?.close();
      source = null;
    };
  }, [taskId, mergeEvents]);

  return { events, connected, loaded };
}
