"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { Pause, Pencil, Play, RotateCw, Trash2 } from "lucide-react";
import { api, errorMessage } from "@/lib/api";
import type { Schedule } from "@/lib/types";
import { Button } from "@/components/ui/Button";
import { Input, Label, Textarea } from "@/components/ui/Field";
import { Modal } from "@/components/ui/Modal";

export function ScheduleActions({
  schedule,
  onChanged,
}: {
  schedule: Schedule;
  onChanged?: () => void;
}) {
  const router = useRouter();
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState("");
  const [editOpen, setEditOpen] = useState(false);
  const [deleteOpen, setDeleteOpen] = useState(false);
  const [name, setName] = useState(schedule.name || "");
  const [expression, setExpression] = useState(schedule.schedule_expression || "");
  const [timezone, setTimezone] = useState(schedule.timezone || "UTC");
  const [objective, setObjective] = useState(schedule.task_template?.objective || "");

  const openEdit = () => {
    setName(schedule.name || "");
    setExpression(schedule.schedule_expression || "");
    setTimezone(schedule.timezone || "UTC");
    setObjective(schedule.task_template?.objective || "");
    setError("");
    setEditOpen(true);
  };

  const toggleEnabled = async () => {
    setBusy("toggle");
    setError("");
    try {
      await api.patch(`/api/schedules/${encodeURIComponent(schedule.id)}`, {
        enabled: !schedule.enabled,
      });
      onChanged?.();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(null);
    }
  };

  const runNow = async () => {
    setBusy("run");
    setError("");
    try {
      const result = await api.post<{ task_id: string }>(
        `/api/schedules/${encodeURIComponent(schedule.id)}/run`,
      );
      router.push(`/tasks/${result.task_id}`);
    } catch (err) {
      setError(errorMessage(err));
      setBusy(null);
    }
  };

  const saveEdit = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!objective.trim() || !expression.trim() || !timezone.trim()) {
      setError("Objective, schedule expression, and timezone are required.");
      return;
    }
    setBusy("edit");
    setError("");
    try {
      await api.patch(`/api/schedules/${encodeURIComponent(schedule.id)}`, {
        name: name.trim() || null,
        schedule_expression: expression.trim(),
        timezone: timezone.trim(),
        objective: objective.trim(),
      });
      setEditOpen(false);
      onChanged?.();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(null);
    }
  };

  const confirmDelete = async () => {
    setBusy("delete");
    setError("");
    try {
      await api.delete(`/api/schedules/${encodeURIComponent(schedule.id)}`);
      setDeleteOpen(false);
      onChanged?.();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(null);
    }
  };

  return (
    <div className="mt-2.5">
      <div className="flex flex-wrap items-center gap-1.5">
        <Button
          type="button"
          variant="secondary"
          size="sm"
          className="h-7 px-2 text-[11px]"
          onClick={runNow}
          loading={busy === "run"}
          title="Run this schedule now without changing its next run time"
        >
          {busy !== "run" ? <RotateCw className="h-3 w-3" /> : null}
          Run now
        </Button>
        <Button
          type="button"
          variant="secondary"
          size="sm"
          className="h-7 px-2 text-[11px]"
          onClick={toggleEnabled}
          loading={busy === "toggle"}
          title={schedule.enabled ? "Pause schedule" : "Resume schedule"}
        >
          {busy !== "toggle" ? (
            schedule.enabled ? <Pause className="h-3 w-3" /> : <Play className="h-3 w-3" />
          ) : null}
          {schedule.enabled ? "Pause" : "Resume"}
        </Button>
        <Button
          type="button"
          variant="secondary"
          size="sm"
          className="h-7 px-2 text-[11px]"
          onClick={openEdit}
          title="Edit schedule"
        >
          <Pencil className="h-3 w-3" />
          Edit
        </Button>
        <Button
          type="button"
          variant="danger"
          size="sm"
          className="h-7 px-2 text-[11px]"
          onClick={() => {
            setError("");
            setDeleteOpen(true);
          }}
          title="Delete schedule"
        >
          <Trash2 className="h-3 w-3" />
          Delete
        </Button>
      </div>
      {error && !editOpen && !deleteOpen ? (
        <p className="mt-1.5 text-[10px] leading-relaxed text-rose-300/80">{error}</p>
      ) : null}

      <Modal
        open={editOpen}
        onClose={() => setEditOpen(false)}
        title="Edit schedule"
        description="Changes sync to the SQLite schedule and the registered Sprite Automation."
      >
        <form onSubmit={saveEdit} className="space-y-4">
          {error ? <p className="text-xs text-rose-300">{error}</p> : null}
          <div>
            <Label htmlFor={`schedule-name-${schedule.id}`}>Name</Label>
            <Input
              id={`schedule-name-${schedule.id}`}
              value={name}
              onChange={(e) => setName(e.target.value)}
              maxLength={80}
              placeholder="Optional schedule name"
            />
          </div>
          <div>
            <Label htmlFor={`schedule-expression-${schedule.id}`}>Schedule expression</Label>
            <Input
              id={`schedule-expression-${schedule.id}`}
              value={expression}
              onChange={(e) => setExpression(e.target.value)}
              maxLength={120}
              placeholder="0 9 * * * or 2026-12-30T17:00:00Z"
              className="font-mono"
              required
            />
            <p className="mt-1 text-[11px] text-zinc-500">
              Use a 5-field cron expression for recurring work, or an ISO-8601 timestamp for a one-time run.
            </p>
          </div>
          <div>
            <Label htmlFor={`schedule-timezone-${schedule.id}`}>Time zone (IANA)</Label>
            <Input
              id={`schedule-timezone-${schedule.id}`}
              value={timezone}
              onChange={(e) => setTimezone(e.target.value)}
              maxLength={64}
              placeholder="America/Los_Angeles"
              className="font-mono"
              required
            />
          </div>
          <div>
            <Label htmlFor={`schedule-objective-${schedule.id}`}>Objective</Label>
            <Textarea
              id={`schedule-objective-${schedule.id}`}
              value={objective}
              onChange={(e) => setObjective(e.target.value)}
              rows={3}
              maxLength={2000}
              required
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" size="sm" onClick={() => setEditOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" variant="primary" size="sm" loading={busy === "edit"}>
              Save changes
            </Button>
          </div>
        </form>
      </Modal>

      <Modal
        open={deleteOpen}
        onClose={() => setDeleteOpen(false)}
        title="Delete schedule"
        description="This removes the schedule and its Sprite Automation. Existing task history is kept."
      >
        <div className="space-y-4">
          {error ? <p className="text-xs text-rose-300">{error}</p> : null}
          <p className="text-sm text-zinc-300">
            Delete <span className="font-semibold text-zinc-100">{schedule.name || "this schedule"}</span>?
          </p>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" size="sm" onClick={() => setDeleteOpen(false)}>
              Cancel
            </Button>
            <Button type="button" variant="danger" size="sm" onClick={confirmDelete} loading={busy === "delete"}>
              Delete schedule
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
