"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { api, errorMessage } from "@/lib/api";
import { Button } from "@/components/ui/Button";
import { Input, Label } from "@/components/ui/Field";
import { ErrorBanner } from "@/components/layout/PageHeader";

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    setError("");
    setBusy(true);
    try {
      await api.post("/api/auth/login", { email, password });
      router.replace("/overview");
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="animate-fade-in">
      <p className="font-mono text-[10px] uppercase tracking-[0.08em] text-signal-400">
        Session / sign in
      </p>
      <h2 className="type-wide mt-4 text-[2.9rem] uppercase text-bone-50">
        Welcome
        <br />
        back.
      </h2>
      <p className="mt-4 text-[13.5px] leading-relaxed text-bone-400">
        Sign in to see what finished, what needs your approval, and what is queued next.
      </p>

      <form onSubmit={submit} className="mt-8 space-y-5">
        {error ? <ErrorBanner message={error} onDismiss={() => setError("")} /> : null}
        <div>
          <Label htmlFor="email">Email address</Label>
          <Input
            id="email"
            type="email"
            autoComplete="email"
            autoFocus
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="you@example.com"
            className="h-12 rounded-none border-2 border-bone-100/25 bg-transparent text-[14px] text-bone-50 placeholder:text-bone-600 focus:border-signal-500 focus:ring-signal-500/20"
          />
        </div>
        <div>
          <Label htmlFor="password">Password</Label>
          <Input
            id="password"
            type="password"
            autoComplete="current-password"
            required
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="Your password"
            className="h-12 rounded-none border-2 border-bone-100/25 bg-transparent text-[14px] text-bone-50 placeholder:text-bone-600 focus:border-signal-500 focus:ring-signal-500/20"
          />
        </div>
        <Button
          type="submit"
          variant="primary"
          size="lg"
          className="mt-1 h-12 w-full rounded-none border-2 border-signal-500 text-[12px] font-bold uppercase tracking-[0.06em]"
          loading={busy}
        >
          Sign in
        </Button>
      </form>

      <div className="mt-8 border-t border-white/15 pt-5 text-[13px] text-bone-400">
        New to Orbit?{" "}
        <Link href="/register" className="orbit-link font-semibold text-bone-50">
          Create a workspace
        </Link>
      </div>
    </div>
  );
}
