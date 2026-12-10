"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { useState, type FormEvent } from "react";

import { Button } from "@/components/ui/Button";
import { ErrorBanner } from "@/components/ui/Feedback";
import { Field, TextInput } from "@/components/ui/Field";
import { PasswordInput } from "@/components/ui/PasswordInput";
import { forgetIssuedTokens } from "@/features/tokens/issuedTokens";
import { apiFetch, errorMessage } from "@/lib/api";
import type { LoginResponse } from "@/types/auth";

function safeNext(value: string | null): string {
  // Only same-site relative paths (prevents open redirects).
  if (!value || !value.startsWith("/") || value.startsWith("//") || value.startsWith("/\\")) return "/";
  return value;
}

export function LoginForm() {
  const router = useRouter();
  const params = useSearchParams();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await apiFetch<LoginResponse>("/api/v1/admin/auth/login", { json: { email, password } });
      // A session that expired in this tab may have left its tokens behind: not for this administrator.
      forgetIssuedTokens();
      setPassword("");
      router.replace(safeNext(params.get("next")));
    } catch (err) {
      setError(errorMessage(err, "Sign-in failed."));
      setBusy(false);
    }
  }

  return (
    <form onSubmit={onSubmit} noValidate className="flex flex-col gap-3.5 rounded-xl border border-line bg-surface p-[22px]">
      <Field label="Email" htmlFor="email">
        <TextInput id="email" type="email" autoComplete="username" required value={email} onChange={(e) => setEmail(e.target.value)} placeholder="you@company.com" />
      </Field>
      <Field label="Password" htmlFor="password">
        <PasswordInput id="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} />
      </Field>
      <ErrorBanner message={error} />
      <Button type="submit" variant="primary" className="h-9 text-sm" disabled={busy || !email || !password}>
        {busy ? "Signing in…" : "Sign in"}
      </Button>
    </form>
  );
}
