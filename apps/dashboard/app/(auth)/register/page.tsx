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
      <p className="mb-4 font-mono text-[11px] text-accent-300">new workspace</p>
      <h2 className="font-display text-[3.35rem] font-normal leading-[0.92] tracking-[-0.015em] text-bone-50">
        Give Orbit its
        <br />
        first goal.
      </h2>
      <p className="mt-4 text-[13.5px] leading-relaxed text-bone-400">
        One account, one persistent agent. Create a goal and Orbit plans the work,
        runs the tools and keeps the deliverable.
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
            className="h-11 text-[14px]"
            maxLength={80}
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
            className="h-11 text-[14px]"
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
          Create workspace
        </Button>
      </form>

      <p className="mt-4 text-[11.5px] leading-relaxed text-bone-600">
        No card required. Passwords are hashed, sessions live in an HttpOnly cookie,
        and every external write asks for approval.
      </p>

      <div className="mt-6 border-t border-white/[0.08] pt-5 text-[13px] text-bone-500">
        Already have a workspace?{" "}
        <Link href="/login" className="orbit-link font-medium">
          Sign in
        </Link>
      </div>
    </div>
  );
}
