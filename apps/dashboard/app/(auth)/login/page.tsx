"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowRight, Lock, Mail } from "lucide-react";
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
      <h2 className="text-2xl font-semibold tracking-tight text-white">Welcome back</h2>
      <p className="mt-1.5 text-sm text-zinc-500">
        Sign in to your Orbit workspace and pick up where your agent left off.
      </p>
      <form onSubmit={submit} className="mt-7 space-y-4">
        {error ? <ErrorBanner message={error} onDismiss={() => setError("")} /> : null}
        <div>
          <Label htmlFor="email">Email</Label>
          <div className="relative">
            <Mail className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-zinc-500" />
            <Input
              id="email"
              type="email"
              autoComplete="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="you@example.com"
              className="pl-9"
            />
          </div>
        </div>
        <div>
          <Label htmlFor="password">Password</Label>
          <div className="relative">
            <Lock className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-zinc-500" />
            <Input
              id="password"
              type="password"
              autoComplete="current-password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••••"
              className="pl-9"
            />
          </div>
        </div>
        <Button type="submit" variant="primary" size="lg" className="w-full" loading={busy}>
          Sign in
          {!busy ? <ArrowRight className="h-4 w-4" /> : null}
        </Button>
      </form>
      <p className="mt-6 text-center text-xs text-zinc-500">
        New to Orbit?{" "}
        <Link href="/register" className="orbit-link font-medium">
          Create an account
        </Link>
      </p>
    </div>
  );
}
