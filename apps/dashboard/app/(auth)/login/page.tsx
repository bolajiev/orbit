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
      <p className="mb-4 font-mono text-[11px] text-accent-300">welcome back</p>
      <h2 className="font-display text-[3.35rem] font-normal leading-[0.92] tracking-[-0.015em] text-bone-50">
        Sign in to
        <br />
        your workspace.
      </h2>
      <p className="mt-4 text-[13.5px] leading-relaxed text-bone-400">
        Pick up where you left off. Orbit has kept the state, the memory and the
        deliverables in place.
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
            className="h-11 text-[14px]"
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
            className="h-11 text-[14px]"
          />
        </div>
        <Button
          type="submit"
          variant="primary"
          size="lg"
          className="mt-1 w-full"
          loading={busy}
        >
          Sign in
        </Button>
      </form>

      <div className="mt-8 border-t border-white/[0.08] pt-5 text-[13px] text-bone-500">
        New to Orbit?{" "}
        <Link href="/register" className="orbit-link font-medium">
          Create a workspace
        </Link>
      </div>
    </div>
  );
}
