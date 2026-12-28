"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { api, errorMessage } from "@/lib/api";
import { Button } from "@/components/ui/Button";
import { Input, Label } from "@/components/ui/Field";
import { ErrorBanner } from "@/components/layout/PageHeader";

export default function RegisterPage() {
  const router = useRouter();
  const [displayName, setDisplayName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    setError("");
    if (password.length < 8) {
      setError("Password must be at least 8 characters.");
      return;
    }
    setBusy(true);
    try {
      await api.post("/api/auth/register", {
        email,
        password,
        display_name: displayName.trim() || undefined,
      });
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
        New workspace / register
      </p>
      <h2 className="type-wide mt-4 text-[2.9rem] uppercase text-bone-50">
        Start
        <br />
        a run.
      </h2>
      <p className="mt-4 text-[13.5px] leading-relaxed text-bone-400">
        One account, one persistent agent. Create a goal; Orbit plans the work, runs the tools
        and keeps the file.
      </p>

      <form onSubmit={submit} className="mt-8 space-y-4">
        {error ? <ErrorBanner message={error} onDismiss={() => setError("")} /> : null}
        <div>
          <Label htmlFor="name">Your name</Label>
          <Input
            id="name"
            autoComplete="name"
            value={displayName}
            onChange={(e) => setDisplayName(e.target.value)}
            placeholder="Optional"
            maxLength={80}
            className="h-12 rounded-none border-2 border-bone-100/25 bg-transparent text-[14px] text-bone-50 placeholder:text-bone-600 focus:border-signal-500 focus:ring-signal-500/20"
          />
        </div>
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
            autoComplete="new-password"
            required
            minLength={8}
            maxLength={72}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="At least 8 characters"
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
          Create workspace
        </Button>
      </form>

      <p className="mt-4 font-mono text-[10px] leading-relaxed text-bone-500">
        No card required. Passwords hashed. HttpOnly session cookie. External writes ask first.
      </p>

      <div className="mt-6 border-t border-white/15 pt-5 text-[13px] text-bone-400">
        Already have a workspace?{" "}
        <Link href="/login" className="orbit-link font-semibold text-bone-50">
          Sign in
        </Link>
      </div>
    </div>
  );
}
