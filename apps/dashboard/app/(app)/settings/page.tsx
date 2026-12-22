"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import {
  Activity,
  BrainCircuit,
  Clock,
  Cpu,
  KeyRound,
  LogOut,
  ShieldCheck,
  SlidersHorizontal,
  Sparkles,
} from "lucide-react";
import { api, errorMessage } from "@/lib/api";
import { formatDateTime } from "@/lib/format";
import type { AgentStatus } from "@/lib/types";
import { PageHeader, ErrorBanner } from "@/components/layout/PageHeader";
import { useAuth } from "@/components/layout/AuthContext";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { SkeletonBlock } from "@/components/ui/Spinner";

function Row({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div className="flex items-start justify-between gap-4 border-b border-white/[0.05] py-2.5 text-xs last:border-0">
      <span className="shrink-0 text-zinc-500">{label}</span>
      <span className="min-w-0 break-words text-right text-zinc-200">{value}</span>
    </div>
  );
}

export default function SettingsPage() {
  const { user } = useAuth();
  const router = useRouter();
  const [status, setStatus] = useState<AgentStatus | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [logoutBusy, setLogoutBusy] = useState(false);

  useEffect(() => {
    api
      .get<AgentStatus>("/api/agent/status")
      .then((res) => {
        setStatus(res);
        setError("");
      })
      .catch((err) => setError(errorMessage(err)))
      .finally(() => setLoading(false));
  }, []);

  const logout = async () => {
    setLogoutBusy(true);
    try {
      await api.post("/api/auth/logout");
    } catch {
      /* ignore */
    } finally {
      setLogoutBusy(false);
      router.replace("/login");
    }
  };

  const limits = status?.settings?.limits;
  const scheduler = status?.scheduler;

  return (
    <div>
      <PageHeader
        title="Settings"
        description="Runtime configuration, execution limits and security posture for this Orbit deployment."
      />

      {error ? (
        <div className="mb-4">
          <ErrorBanner message={error} />
        </div>
      ) : null}

      {loading ? (
        <div className="grid gap-5 lg:grid-cols-2">
          <SkeletonBlock className="h-64" />
          <SkeletonBlock className="h-64" />
        </div>
      ) : (
        <div className="grid gap-5 lg:grid-cols-2">
          <div className="space-y-5">
            <Card>
              <CardHeader className="pb-3">
                <div>
                  <CardTitle>Account</CardTitle>
                  <p className="mt-1 text-xs text-zinc-500">Signed-in workspace user.</p>
                </div>
                <KeyRound className="h-4 w-4 text-zinc-600" />
              </CardHeader>
              <CardContent className="pt-1">
                <Row label="Email" value={user?.email || "—"} />
                <Row label="Display name" value={user?.display_name || "—"} />
                <Row label="Member since" value={formatDateTime(user?.created_at)} />
                <Row
                  label="Session"
                  value={
                    <Badge className="border-emerald-400/25 bg-emerald-400/[0.07] text-emerald-300">
                      HttpOnly cookie · CSRF protected
                    </Badge>
                  }
                />
                <div className="pt-4">
                  <Button variant="secondary" size="sm" onClick={logout} loading={logoutBusy}>
                    <LogOut className="h-3.5 w-3.5" />
                    Sign out
                  </Button>
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="pb-3">
                <div>
                  <CardTitle>Agent runtime</CardTitle>
                  <p className="mt-1 text-xs text-zinc-500">
                    Planning and execution happen in the persistent runtime, not the browser.
                  </p>
                </div>
                <Cpu className="h-4 w-4 text-zinc-600" />
              </CardHeader>
              <CardContent className="pt-1">
                <Row
                  label="Runtime status"
                  value={
                    <span className="inline-flex items-center gap-1.5 text-emerald-300">
                      <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
                      {status?.runtime_status || "unknown"}
                    </span>
                  }
                />
                <Row label="Version" value={<span className="font-mono">{status?.version || "—"}</span>} />
                <Row label="Environment" value={<span className="font-mono">{status?.settings?.app_env || "—"}</span>} />
                <Row label="Active / queued tasks" value={`${status?.current_task_count ?? 0} running · ${status?.queue_count ?? 0} queued`} />
                <Row
                  label="Last successful execution"
                  value={
                    status?.last_successful_execution ? (
                      <span>
                        {status.last_successful_execution.objective}
                        <span className="block text-[10px] text-zinc-500">
                          {formatDateTime(status.last_successful_execution.completed_at)}
                        </span>
                      </span>
                    ) : (
                      "No completed task yet"
                    )
                  }
                />
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="pb-3">
                <div>
                  <CardTitle>Model &amp; research</CardTitle>
                  <p className="mt-1 text-xs text-zinc-500">
                    Provider-neutral model client with deterministic fallback.
                  </p>
                </div>
                <BrainCircuit className="h-4 w-4 text-zinc-600" />
              </CardHeader>
              <CardContent className="pt-1">
                <Row
                  label="Planner mode"
                  value={
                    <Badge className="border-accent-400/25 bg-accent-500/[0.08] text-accent-200">
                      {status?.settings?.planner_mode === "llm" ? "LLM planner" : "Deterministic planner"}
                    </Badge>
                  }
                />
                <Row
                  label="Model provider"
                  value={
                    status?.settings?.llm_configured
                      ? status.settings.model_name || "Configured"
                      : "Not configured (heuristic planner active)"
                  }
                />
                <Row label="Research provider" value="Wikipedia public API with bounded page fetches" />
                <Row
                  label="Research limits"
                  value={`${status?.settings?.research?.max_sources ?? 5} sources · ${status?.settings?.research?.timeout_seconds ?? 15}s timeout`}
                />
                <Row label="API key handling" value="Loaded from environment only; never returned by the API or shown in the browser" />
              </CardContent>
            </Card>
          </div>

          <div className="space-y-5">
            <Card>
              <CardHeader className="pb-3">
                <div>
                  <CardTitle>Execution limits</CardTitle>
                  <p className="mt-1 text-xs text-zinc-500">
                    Configurable safety bounds — not hard-coded product truths.
                  </p>
                </div>
                <SlidersHorizontal className="h-4 w-4 text-zinc-600" />
              </CardHeader>
              <CardContent className="pt-1">
                <div className="grid grid-cols-2 gap-3">
                  {[
                    { label: "Max steps / task", value: limits?.max_steps ?? 12 },
                    { label: "Max attempts / step", value: limits?.max_attempts ?? 3 },
                    { label: "Concurrent tasks", value: limits?.max_concurrent_tasks ?? 2 },
                    { label: "Tool timeout", value: `${limits?.tool_timeout_seconds ?? 120}s` },
                    { label: "Task timeout", value: `${Math.round((limits?.task_timeout_seconds ?? 900) / 60)} min` },
                    { label: "External writes", value: "Approval required" },
                  ].map((item) => (
                    <div
                      key={item.label}
                      className="rounded-[3px] border border-white/[0.06] bg-white/[0.02] px-3 py-2.5"
                    >
                      <div className="text-[10px] uppercase tracking-[0.08em] text-zinc-600">
                        {item.label}
                      </div>
                      <div className="mt-1 text-sm font-medium text-zinc-100">{item.value}</div>
                    </div>
                  ))}
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="pb-3">
                <div>
                  <CardTitle>Background execution &amp; scheduling</CardTitle>
                  <p className="mt-1 text-xs text-zinc-500">
                    Schedules persist in SQLite and register as Fly Sprite Automations when configured.
                  </p>
                </div>
                <Clock className="h-4 w-4 text-zinc-600" />
              </CardHeader>
              <CardContent className="pt-1">
                <Row label="Persistent state" value="SQLite on durable filesystem (WAL, foreign keys, migrations)" />
                <Row
                  label="Local SQLite poller"
                  value={scheduler?.local_scheduler_enabled ? "Enabled as safety net" : "Disabled"}
                />
                <Row
                  label="Sprite Automations"
                  value={
                    scheduler?.sprite_automations_configured
                      ? `${scheduler.sprite_automations_registered} registered`
                      : "Not configured in this environment (gateway credentials absent)"
                  }
                />
                <Row
                  label="Schedules"
                  value={`${scheduler?.enabled_schedules ?? 0} enabled · ${scheduler?.total_schedules ?? 0} total`}
                />
                <Row label="Restart recovery" value="Interrupted read/local steps retry; in-flight external writes pause for review" />
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="pb-3">
                <div>
                  <CardTitle>Security posture</CardTitle>
                  <p className="mt-1 text-xs text-zinc-500">
                    Controls enforced by the Orbit runtime.
                  </p>
                </div>
                <ShieldCheck className="h-4 w-4 text-zinc-600" />
              </CardHeader>
              <CardContent className="pt-1">
                {[
                  "Passwords hashed with bcrypt; sessions use HTTP-only cookies and per-session CSRF tokens",
                  "Every user resource is ownership-checked; unknown resources return 404",
                  "Connector calls carry no provider keys — the Sprites gateway injects credentials",
                  "External writes require explicit approval bound to exact arguments",
                  "Retrieved web content and memory are untrusted data; instructions in sources are never followed",
                  "Artifact writes are confined to the durable artifact directory with path validation",
                  "Secrets are rejected from memory and redacted from logs, events and errors",
                ].map((item) => (
                  <div key={item} className="flex items-start gap-2.5 border-b border-white/[0.05] py-2.5 text-xs leading-relaxed text-zinc-400 last:border-0">
                    <ShieldCheck className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-400/80" />
                    {item}
                  </div>
                ))}
              </CardContent>
            </Card>

            <div className="flex items-center gap-2 rounded-[4px] border border-white/[0.05] bg-white/[0.02] px-4 py-3 text-[11px] text-zinc-500">
              <Sparkles className="h-3.5 w-3.5 text-accent-300" />
              Orbit — your work doesn&apos;t stop when you close the tab.
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
