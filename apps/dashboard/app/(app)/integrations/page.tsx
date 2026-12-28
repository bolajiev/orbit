"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import {
  AlertTriangle,
  Box as BoxIcon,
  CheckCircle2,
  CircleDot,
  ExternalLink,
  Github,
  KeyRound,
  Plug,
  PlugZap,
  RefreshCw,
  ShieldCheck,
  Terminal,
  Waypoints,
  XCircle,
} from "lucide-react";
import { api, errorMessage } from "@/lib/api";
import { cn, formatDateTime, relativeTime } from "@/lib/format";
import type {
  ConnectorEntry,
  IntegrationCatalogItem,
  IntegrationResponse,
} from "@/lib/types";
import { PageHeader, ErrorBanner } from "@/components/layout/PageHeader";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { SkeletonBlock } from "@/components/ui/Spinner";

const ICONS: Record<string, React.ComponentType<{ className?: string }>> = {
  github: Github,
  box: BoxIcon,
  openrouter: Waypoints,
};

function statusMeta(status: string) {
  switch (status) {
    case "connected":
      return {
        label: "Connected",
        badge: "border-emerald-400/30 bg-emerald-400/[0.08] text-emerald-300",
        dot: "bg-emerald-400",
      };
    case "restricted":
      return {
        label: "Restricted",
        badge: "border-amber-400/30 bg-amber-400/[0.08] text-amber-200",
        dot: "bg-amber-400",
      };
    case "available":
      return {
        label: "Setup required",
        badge: "border-sky-400/25 bg-sky-400/[0.08] text-sky-300",
        dot: "bg-sky-400",
      };
    default:
      return {
        label: "Not discovered",
        badge: "border-white/10 bg-white/[0.03] text-zinc-400",
        dot: "bg-zinc-500",
      };
  }
}

interface ProviderView {
  name: string;
  displayName: string;
  description: string;
  status: string;
  entry: ConnectorEntry | null;
  catalog: IntegrationCatalogItem | null;
}

export default function IntegrationsPage() {
  const [data, setData] = useState<IntegrationResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [testing, setTesting] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<Record<string, { ok: boolean; message: string }>>({});

  const load = useCallback(async () => {
    try {
      const res = await api.get<IntegrationResponse>("/api/integrations");
      setData(res);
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

  const runTest = async (name: string) => {
    setTesting(name);
    setError("");
    try {
      const res = await api.post<{ detail: string; upstream_status: number | null }>(
        `/api/integrations/${name}/test`,
      );
      setFeedback((prev) => ({
        ...prev,
        [name]: {
          ok: true,
          message: `${res.detail}${res.upstream_status ? ` (HTTP ${res.upstream_status})` : ""}`,
        },
      }));
    } catch (err) {
      setFeedback((prev) => ({ ...prev, [name]: { ok: false, message: errorMessage(err) } }));
    } finally {
      setTesting(null);
      await load();
    }
  };

  const { providers, extraAvailable } = useMemo<{ providers: ProviderView[]; extraAvailable: number }>(() => {
    if (!data) return { providers: [], extraAvailable: 0 };
    const catalog = data.catalog || [];
    const catalogNames = new Set(catalog.map((c) => c.name));
    const allEntries = [...data.connections, ...data.restricted, ...data.available];
    const views: ProviderView[] = catalog.map((item) => {
      const entry =
        data.connections.find((e) => e.name === item.name || e.provider === item.name) ||
        data.restricted.find((e) => e.name === item.name || e.provider === item.name) ||
        data.available.find((e) => e.name === item.name || e.provider === item.name) ||
        null;
      return {
        name: item.name,
        displayName: item.display_name,
        description: item.test_operation,
        status: entry?.status || "not_found",
        entry,
        catalog: item,
      };
    });
    for (const entry of allEntries) {
      if (
        catalogNames.has(entry.name) ||
        catalogNames.has(entry.provider) ||
        entry.status === "available"
      ) {
        continue;
      }
      if (!views.some((v) => v.name === entry.name || v.name === entry.provider)) {
        views.push({
          name: entry.name,
          displayName: entry.display_name || entry.name,
          description: entry.description || "Discovered through the Sprites connector gateway.",
          status: entry.status,
          entry,
          catalog: null,
        });
      }
    }
    const extra = data.available.filter(
      (e) => !catalogNames.has(e.name) && !catalogNames.has(e.provider),
    ).length;
    return { providers: views, extraAvailable: extra };
  }, [data]);

  const gatewayReady = data?.mode === "sprites_gateway";

  return (
    <div>
      <PageHeader
        title="Integrations"
        description="Connected services through Fly Sprites Connectors. Provider credentials stay in the Sprite gateway — Orbit never receives or stores service keys."
        actions={
          <Button variant="secondary" size="sm" onClick={() => load()} title="Refresh discovery">
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </Button>
        }
      />

      {error ? (
        <div className="mb-4">
          <ErrorBanner message={error} onDismiss={() => setError("")} />
        </div>
      ) : null}

      {loading ? (
        <div className="space-y-4">
          <SkeletonBlock className="h-28" />
          <div className="grid gap-4 lg:grid-cols-2">
            <SkeletonBlock className="h-64" />
            <SkeletonBlock className="h-64" />
          </div>
        </div>
      ) : data ? (
        <div className="space-y-5">
          {gatewayReady ? (
            <Card
              className={cn(
                "border-emerald-400/20 bg-gradient-to-r from-emerald-400/[0.06] to-ink-850/90",
              )}
            >
              <CardContent className="flex flex-col gap-3 p-5 sm:flex-row sm:items-center sm:justify-between">
                <div className="flex items-start gap-3">
                  <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-[4px] border border-emerald-400/25 bg-emerald-400/[0.1] text-emerald-300">
                    <PlugZap className="h-4 w-4" />
                  </div>
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <h2 className="text-sm font-semibold text-emerald-100">
                        Sprites connector gateway detected
                      </h2>
                      <Badge className="border-emerald-400/25 bg-emerald-400/[0.08] text-emerald-300">
                        {data.connections.length} connected
                      </Badge>
                    </div>
                    <p className="mt-1 text-xs leading-relaxed text-zinc-400">
                      Discovery answered from{" "}
                      <code className="font-mono text-[11px] text-zinc-300">
                        {data.source === "configured_url" ? "configured gateway endpoint" : "sprite.internal/v1/gateway/list"}
                      </code>
                      . Gateway URLs are supplied by discovery; Orbit never invents endpoints or
                      reads provider credentials.
                    </p>
                  </div>
                </div>
                <div className="shrink-0 text-[11px] text-zinc-500">
                  Checked {relativeTime(data.checked_at)}
                </div>
              </CardContent>
            </Card>
          ) : (
            <Card className="border-amber-400/20 bg-gradient-to-r from-amber-400/[0.05] to-ink-850/90">
              <CardContent className="p-5">
                <div className="flex items-start gap-3">
                  <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-[4px] border border-amber-400/25 bg-amber-400/[0.1] text-amber-300">
                    <AlertTriangle className="h-4 w-4" />
                  </div>
                  <div className="min-w-0">
                    <h2 className="text-sm font-semibold text-amber-100">
                      No Sprites connector gateway detected in this runtime
                    </h2>
                    <p className="mt-1 break-words text-xs leading-relaxed text-zinc-400">
                      {data.error ||
                        "Discovery did not find an available connector gateway. Orbit reports this truthfully and does not fabricate a connected state."}
                    </p>
                    <div className="mt-3 grid gap-2 text-[11px] text-zinc-400 sm:grid-cols-3">
                      <div className="rounded-[3px] border border-white/[0.06] bg-ink-950/40 p-2.5">
                        <div className="mb-1 flex items-center gap-1.5 font-medium text-zinc-300">
                          <Terminal className="h-3 w-3" /> 1 · Run on a Sprite
                        </div>
                        Orbit must execute inside a Fly.io Sprite so{" "}
                        <code className="font-mono">sprite.internal</code> is reachable.
                      </div>
                      <div className="rounded-[3px] border border-white/[0.06] bg-ink-950/40 p-2.5">
                        <div className="mb-1 flex items-center gap-1.5 font-medium text-zinc-300">
                          <Plug className="h-3 w-3" /> 2 · Discover connectors
                        </div>
                        <code className="font-mono text-[10px] text-zinc-300">
                          sprite-env connectors find github
                        </code>{" "}
                        — connect the provider and grant this Sprite access in the Sprites dashboard.
                      </div>
                      <div className="rounded-[3px] border border-white/[0.06] bg-ink-950/40 p-2.5">
                        <div className="mb-1 flex items-center gap-1.5 font-medium text-zinc-300">
                          <KeyRound className="h-3 w-3" /> 3 · Gateway auth
                        </div>
                        The gateway identifies the calling Sprite; no API key is ever pasted into
                        Orbit.
                      </div>
                    </div>
                  </div>
                </div>
              </CardContent>
            </Card>
          )}

          <div className="grid gap-4 lg:grid-cols-2">
            {providers.map((provider) => {
              const sm = statusMeta(provider.status);
              const Icon = ICONS[provider.name] || Plug;
              const entry = provider.entry;
              const check = data.last_checks?.[provider.name];
              const fb = feedback[provider.name];
              const connected = provider.status === "connected";
              return (
                <Card key={provider.name} className="flex flex-col">
                  <CardHeader className="pb-3">
                    <div className="flex items-start gap-3">
                      <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-[4px] border border-white/[0.08] bg-white/[0.03] text-zinc-200">
                        <Icon className="h-5 w-5" />
                      </div>
                      <div className="min-w-0">
                        <div className="flex flex-wrap items-center gap-2">
                          <CardTitle className="text-[15px]">{provider.displayName}</CardTitle>
                          <Badge className={sm.badge}>
                            <span className={cn("h-1.5 w-1.5 rounded-full", sm.dot)} />
                            {sm.label}
                          </Badge>
                        </div>
                        <p className="mt-1 text-xs leading-relaxed text-zinc-500">
                          {connected
                            ? "Gateway access policy grants this Sprite access."
                            : provider.status === "restricted"
                              ? entry?.access_reason || "The provider exists, but this Sprite is not allowed to use it."
                              : provider.status === "available"
                                ? entry?.next_step || "Available to set up in the Sprites dashboard."
                                : gatewayReady
                                  ? "No matching connection was returned by connector discovery for this Sprite."
                                  : "Requires a reachable Sprites connector gateway."}
                        </p>
                      </div>
                    </div>
                  </CardHeader>
                  <CardContent className="flex flex-1 flex-col gap-3.5 pt-1">
                    <div>
                      <div className="orbit-label">Capabilities</div>
                      <ul className="space-y-1.5">
                        {(provider.catalog?.capabilities || entry?.capabilities || []).map((cap, idx) => (
                          <li key={idx} className="flex items-start gap-2 text-xs leading-relaxed text-zinc-400">
                            <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-zinc-600" />
                            {cap}
                          </li>
                        ))}
                      </ul>
                    </div>
                    {entry?.supported_tools?.length || provider.catalog?.supported_tools?.length ? (
                      <div>
                        <div className="orbit-label">Orbit tools</div>
                        <div className="flex flex-wrap gap-1.5">
                          {(entry?.supported_tools || provider.catalog?.supported_tools || []).map(
                            (tool) => (
                              <code
                                key={tool}
                                className="rounded border border-white/[0.07] bg-white/[0.03] px-1.5 py-0.5 font-mono text-[10px] text-zinc-300"
                              >
                                {tool}
                              </code>
                            ),
                          )}
                        </div>
                      </div>
                    ) : null}
                    {connected && entry?.gateway_base_url ? (
                      <div className="rounded-[3px] border border-white/[0.06] bg-ink-950/50 px-3 py-2">
                        <div className="orbit-label mb-1">Gateway URL (from discovery)</div>
                        <div className="break-all font-mono text-[10px] leading-relaxed text-zinc-400">
                          {entry.gateway_base_url}
                        </div>
                        {entry.scopes?.length ? (
                          <div className="mt-1.5 text-[10px] text-zinc-600">
                            Scopes: {entry.scopes.join(", ")}
                          </div>
                        ) : null}
                      </div>
                    ) : null}
                    {entry?.setup_url ? (
                      <a
                        href={entry.setup_url}
                        target="_blank"
                        rel="noreferrer"
                        className="orbit-link inline-flex items-center gap-1 text-xs"
                      >
                        Open connector setup <ExternalLink className="h-3 w-3" />
                      </a>
                    ) : null}
                    <div className="mt-auto space-y-2 border-t border-white/[0.05] pt-3">
                      {check ? (
                        <div className="flex items-start gap-2 text-[11px] leading-relaxed">
                          {check.status === "ok" ? (
                            <CircleDot className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-400" />
                          ) : (
                            <XCircle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-rose-400" />
                          )}
                          <div className="min-w-0">
                            <div className={check.status === "ok" ? "text-emerald-200/90" : "text-rose-200/90"}>
                              Last test {check.status === "ok" ? "succeeded" : "failed"}
                              {check.upstream_status ? ` · HTTP ${check.upstream_status}` : ""} ·{" "}
                              {relativeTime(check.created_at)}
                            </div>
                            <div className="mt-0.5 break-words text-zinc-500">{check.detail}</div>
                          </div>
                        </div>
                      ) : (
                        <div className="text-[11px] text-zinc-600">
                          No test recorded yet for this connector.
                        </div>
                      )}
                      {fb ? (
                        <div
                          className={cn(
                            "rounded-[3px] border px-2.5 py-2 text-[11px] leading-relaxed",
                            fb.ok
                              ? "border-emerald-400/20 bg-emerald-400/[0.05] text-emerald-200/90"
                              : "border-rose-400/20 bg-rose-400/[0.05] text-rose-200/90",
                          )}
                        >
                          {fb.message}
                        </div>
                      ) : null}
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-[10px] text-zinc-600">
                          {provider.catalog?.test_operation || "Read-only gateway request"}
                        </span>
                        <Button
                          variant="secondary"
                          size="sm"
                          disabled={!connected || testing !== null}
                          loading={testing === provider.name}
                          onClick={() => runTest(provider.name)}
                          title={
                            connected
                              ? "Send a permitted read-only request through the connector gateway"
                              : "Connect this provider and grant Sprite access first"
                          }
                        >
                          Test connection
                        </Button>
                      </div>
                    </div>
                  </CardContent>
                </Card>
              );
            })}
          </div>

          {extraAvailable > 0 ? (
            <p className="font-mono text-[10px] uppercase tracking-[0.04em] text-bone-500">
              {extraAvailable} more providers are available to connect in the Sprites dashboard for this organization.
            </p>
          ) : null}

          <Card>
            <CardContent className="flex flex-col gap-4 p-5 sm:flex-row sm:items-start">
              <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-[4px] border border-accent-400/20 bg-accent-500/[0.08] text-accent-300">
                <ShieldCheck className="h-4 w-4" />
              </div>
              <div className="min-w-0">
                <h2 className="text-sm font-semibold text-zinc-100">How connector authentication works</h2>
                <p className="mt-1.5 max-w-3xl text-xs leading-relaxed text-zinc-500">
                  Orbit discovers connector gateway URLs from the Sprites gateway. Requests are sent
                  to <code className="font-mono text-zinc-400">gateway_base_url + path</code> with
                  no Authorization header. The Sprites gateway identifies the calling Sprite,
                  enforces the connector&apos;s access policy, and injects the stored provider
                  credential upstream. No service key is stored in Orbit, sent to the browser, or
                  written to task events or logs. External writes remain gated by explicit user
                  approval inside a task.
                </p>
                <div className="mt-3 flex flex-wrap gap-2 text-[11px] text-zinc-500">
                  <span className="orbit-chip">
                    Discovery <code className="font-mono">{data.setup_help.discovery_command}</code>
                  </span>
                  <span className="orbit-chip">
                    Gateway list <code className="font-mono">{data.setup_help.list_endpoint}</code>
                  </span>
                  <span className="orbit-chip">Last discovery {formatDateTime(data.checked_at)}</span>
                </div>
              </div>
            </CardContent>
          </Card>
        </div>
      ) : null}
    </div>
  );
}
