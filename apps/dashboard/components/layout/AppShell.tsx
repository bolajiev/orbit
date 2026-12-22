"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  BrainCircuit,
  CircleDot,
  FileText,
  FolderKanban,
  LayoutDashboard,
  ListChecks,
  LogOut,
  Menu,
  Plug,
  Plus,
  Settings,
  X,
} from "lucide-react";
import { api, errorMessage } from "@/lib/api";
import { cn, relativeTime } from "@/lib/format";
import type { AgentStatus, User } from "@/lib/types";
import { AuthContext } from "./AuthContext";
import { OrbitLogo, OrbitMark } from "./Logo";

const NAV_GROUPS = [
  {
    label: "Workspace",
    items: [
      { href: "/overview", label: "Overview", icon: LayoutDashboard },
      { href: "/tasks", label: "Tasks", icon: ListChecks },
      { href: "/projects", label: "Projects", icon: FolderKanban },
      { href: "/memory", label: "Memory", icon: BrainCircuit },
      { href: "/artifacts", label: "Deliverables", icon: FileText },
    ],
  },
  {
    label: "System",
    items: [
      { href: "/integrations", label: "Integrations", icon: Plug },
      { href: "/settings", label: "Settings", icon: Settings },
    ],
  },
];

function pageTitle(pathname: string): string {
  if (pathname.startsWith("/tasks/")) return "Task detail";
  if (pathname.startsWith("/tasks")) return "Tasks";
  if (pathname.startsWith("/projects")) return "Projects";
  if (pathname.startsWith("/memory")) return "Memory";
  if (pathname.startsWith("/artifacts")) return "Deliverables";
  if (pathname.startsWith("/integrations")) return "Integrations";
  if (pathname.startsWith("/settings")) return "Settings";
  return "Overview";
}

function initials(user: User): string {
  const source = user.display_name || user.email;
  const parts = source.split(/[\s@._-]+/).filter(Boolean);
  return (parts[0]?.[0] || "O").toUpperCase() + (parts[1]?.[0] || parts[0]?.[1] || "").toUpperCase();
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const [user, setUser] = useState<User | null>(null);
  const [authState, setAuthState] = useState<"loading" | "authed" | "anon">("loading");
  const [status, setStatus] = useState<AgentStatus | null>(null);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [logoutBusy, setLogoutBusy] = useState(false);

  const refreshUser = useCallback(async () => {
    try {
      const me = await api.get<{ user: User }>("/api/auth/me");
      setUser(me.user);
      setAuthState("authed");
    } catch {
      setUser(null);
      setAuthState("anon");
      router.replace("/login");
    }
  }, [router]);

  useEffect(() => {
    refreshUser();
  }, [refreshUser]);

  useEffect(() => {
    const onUnauthorized = () => {
      setUser(null);
      setAuthState("anon");
      router.replace("/login");
    };
    window.addEventListener("orbit:unauthorized", onUnauthorized);
    return () => window.removeEventListener("orbit:unauthorized", onUnauthorized);
  }, [router]);

  useEffect(() => {
    setMobileOpen(false);
  }, [pathname]);

  useEffect(() => {
    if (authState !== "authed") return;
    let active = true;
    const load = async () => {
      try {
        const next = await api.get<AgentStatus>("/api/agent/status");
        if (active) setStatus(next);
      } catch {
        /* transient; next tick retries */
      }
    };
    load();
    const timer = setInterval(load, 12000);
    return () => {
      active = false;
      clearInterval(timer);
    };
  }, [authState]);

  const handleLogout = async () => {
    setLogoutBusy(true);
    try {
      await api.post("/api/auth/logout");
    } catch {
      /* cookie may already be invalid */
    } finally {
      setLogoutBusy(false);
      setUser(null);
      router.replace("/login");
    }
  };

  const authValue = useMemo(() => ({ user, refreshUser }), [user, refreshUser]);

  if (authState !== "authed" || !user) {
    return (
      <div className="flex min-h-screen items-center justify-center">
        <div className="flex flex-col items-center gap-3 text-bone-500">
          <OrbitMark className="h-10 w-10 animate-pulse-soft" />
          <span className="font-mono text-[10px] uppercase tracking-[0.14em] text-bone-500">
            Connecting to Orbit
          </span>
        </div>
      </div>
    );
  }

  const connectedNames = status?.connector_health?.connected || [];
  const gatewayReady = status?.connector_health?.mode === "sprites_gateway";

  const sidebar = (
    <div className="flex h-full flex-col">
      <div className="flex h-16 items-center justify-between px-5">
        <OrbitLogo href="/overview" />
        <button
          type="button"
          className="rounded-[3px] p-1.5 text-bone-500 hover:bg-white/[0.05] hover:text-bone-100 lg:hidden"
          onClick={() => setMobileOpen(false)}
          aria-label="Close navigation"
        >
          <X className="h-4 w-4" />
        </button>
      </div>
      <nav className="flex-1 space-y-6 overflow-y-auto px-3 py-4">
        {NAV_GROUPS.map((group) => (
          <div key={group.label}>
            <div className="mb-2 px-3 font-mono text-[9.5px] uppercase tracking-[0.1em] text-bone-600">
              {group.label}
            </div>
            <div className="space-y-0.5">
              {group.items.map((item) => {
                const active =
                  pathname === item.href || pathname.startsWith(`${item.href}/`);
                const Icon = item.icon;
                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    className={cn(
                      "group relative flex items-center gap-2.5 border-l-2 py-2 pl-2.5 pr-2 text-[13px] font-medium transition-colors",
                      active
                        ? "border-signal-500 bg-white/[0.055] text-bone-50"
                        : "border-transparent text-bone-400 hover:border-white/20 hover:bg-white/[0.03] hover:text-bone-100",
                    )}
                  >
                    <Icon
                      className={cn(
                        "h-4 w-4 shrink-0",
                        active ? "text-signal-400" : "text-bone-600 group-hover:text-bone-300",
                      )}
                    />
                    {item.label}
                  </Link>
                );
              })}
            </div>
          </div>
        ))}
      </nav>
      <div className="border-t border-white/[0.1] px-3 py-3">
        <div className="mb-3 border border-white/15 bg-white/[0.02] px-2.5 py-2 font-mono text-[9.5px] uppercase leading-relaxed tracking-[0.05em] text-bone-500">
          <div className="flex justify-between gap-2">
            <span>Runtime</span>
            <span className="text-positive">online</span>
          </div>
          <div className="mt-0.5 flex justify-between gap-2">
            <span>{status?.settings?.version ? `v${status.settings.version}` : "orbit"}</span>
            <span>fra / fly.io</span>
          </div>
        </div>
        <div className="flex items-center gap-2.5 px-1 py-1">
          <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-none border border-white/20 bg-white/[0.05] font-mono text-[10px] font-semibold text-bone-100">
            {initials(user)}
          </div>
          <div className="min-w-0 flex-1">
            <div className="truncate text-xs font-medium text-bone-100">
              {user.display_name || user.email.split("@")[0]}
            </div>
            <div className="truncate text-[11px] text-bone-500">{user.email}</div>
          </div>
          <button
            type="button"
            onClick={handleLogout}
            disabled={logoutBusy}
            title="Sign out"
            className="rounded-[3px] p-1.5 text-bone-500 transition hover:bg-white/[0.06] hover:text-bone-100 disabled:opacity-50"
          >
            <LogOut className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>
    </div>
  );

  return (
    <AuthContext.Provider value={authValue}>
      <div className="min-h-screen">
        {/* Desktop sidebar */}
        <aside className="fixed inset-y-0 left-0 z-40 hidden w-60 border-r border-white/[0.1] bg-ink-900 lg:block">
          {sidebar}
        </aside>

        {/* Mobile drawer */}
        {mobileOpen ? (
          <div className="fixed inset-0 z-50 lg:hidden">
            <div
              className="absolute inset-0 bg-black/70 backdrop-blur-sm"
              onClick={() => setMobileOpen(false)}
              aria-hidden="true"
            />
            <aside className="absolute inset-y-0 left-0 w-72 animate-fade-in border-r border-white/15 bg-ink-900">
              {sidebar}
            </aside>
          </div>
        ) : null}

        <div className="lg:pl-60">
          <header className="sticky top-0 z-30 flex h-14 items-center justify-between gap-3 border-b border-white/[0.1] bg-ink-950/95 px-4 backdrop-blur-md sm:px-6 lg:px-8">
            <div className="flex min-w-0 items-center gap-3">
              <button
                type="button"
                onClick={() => setMobileOpen(true)}
                className="rounded-[3px] p-1.5 text-bone-400 hover:bg-white/[0.05] hover:text-bone-50 lg:hidden"
                aria-label="Open navigation"
              >
                <Menu className="h-5 w-5" />
              </button>
              <span className="truncate font-mono text-[10px] uppercase tracking-[0.1em] text-bone-300">
                {pageTitle(pathname)}
              </span>
              <span className="hidden items-center gap-1.5 font-mono text-[10px] text-bone-600 sm:inline-flex">
                <span>/</span>
                {pathname.startsWith("/tasks/") ? (
                  <span>{pathname.split("/").pop()?.slice(0, 14)}</span>
                ) : (
                  "orbit"
                )}
              </span>
            </div>
            <div className="flex items-center gap-2">
              <Link
                href="/integrations"
                className={cn(
                  "hidden items-center gap-1.5 rounded-[3px] border px-2.5 py-1.5 font-mono text-[10px] uppercase tracking-[0.03em] transition sm:inline-flex",
                  connectedNames.length > 0
                    ? "border-emerald-400/25 bg-emerald-400/[0.07] text-emerald-300 hover:bg-emerald-400/10"
                    : gatewayReady
                      ? "border-sky-400/20 bg-sky-400/[0.06] text-sky-300 hover:bg-sky-400/10"
                      : "border-white/[0.08] bg-white/[0.025] text-bone-400 hover:border-white/15 hover:text-bone-100",
                )}
                title={
                  connectedNames.length > 0
                    ? `Connected connectors: ${connectedNames.join(", ")}`
                    : gatewayReady
                      ? "Sprites connector gateway detected"
                      : "No Sprites connector gateway detected in this runtime"
                }
              >
                <Plug className="h-3 w-3" />
                {connectedNames.length > 0
                  ? `${connectedNames.length} connector${connectedNames.length > 1 ? "s" : ""}`
                  : gatewayReady
                    ? "Gateway ready"
                    : "Connectors unavailable"}
              </Link>
              <span
                className="hidden items-center gap-1.5 rounded-[3px] border border-white/[0.14] bg-transparent px-2.5 py-1.5 font-mono text-[10px] uppercase tracking-[0.03em] text-bone-300 md:inline-flex"
                title={status ? `Last checked ${relativeTime(status.time)}` : "Agent status"}
              >
                <span className="relative flex h-1.5 w-1.5">
                  <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-signal-500 opacity-40" />
                  <span className="relative inline-flex h-1.5 w-1.5 rounded-full bg-signal-500" />
                </span>
                Agent online
                {status ? (
                  <span className="text-bone-500">
                    · {status.current_task_count} running
                  </span>
                ) : null}
              </span>
              <Link
                href="/overview#composer"
                className="inline-flex h-8 items-center gap-1.5 rounded-[3px] border border-signal-500 bg-signal-500 px-3 text-[11px] font-bold uppercase tracking-[0.03em] text-ink-950 transition hover:border-signal-400 hover:bg-signal-400"
              >
                <Plus className="h-3.5 w-3.5" />
                <span className="hidden sm:inline">New task</span>
                <span className="sm:hidden">New</span>
              </Link>
            </div>
          </header>
          <main className="mx-auto w-full max-w-[1400px] px-4 py-6 sm:px-6 lg:px-8 lg:py-8">
            {children}
          </main>
        </div>
      </div>
    </AuthContext.Provider>
  );
}
