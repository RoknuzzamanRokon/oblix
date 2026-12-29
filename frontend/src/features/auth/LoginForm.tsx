"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { useState, type FormEvent } from "react";

import { cn } from "@/components/ui/cn";
import { ErrorBanner } from "@/components/ui/Feedback";
import { inputClass } from "@/components/ui/Field";
import { PasswordInput } from "@/components/ui/PasswordInput";
import { ApiError, apiFetch, errorMessage } from "@/lib/api";
import type { LoginResponse } from "@/types/auth";

function safeNext(value: string | null): string {
  // Only same-site relative paths (prevents open redirects).
  if (!value || !value.startsWith("/") || value.startsWith("//") || value.startsWith("/\\")) return "/";
  return value;
}

function loginError(err: unknown): string {
  if (err instanceof ApiError && err.code === "RATE_LIMITED") return "Too many sign-in attempts from this network. Wait a few minutes and try again.";
  if (err instanceof ApiError && err.status === 0) return "OBLIX could not be reached. Check that the backend is running.";
  // The backend answers wrong password, unknown email and locked account with the same message on purpose.
  return errorMessage(err, "Sign-in failed.");
}

const FIELD = "min-h-10 px-3 py-2 text-sm";

export function LoginForm() {
  const router = useRouter();
  const params = useSearchParams();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!email || !password || busy) return;
    setBusy(true);
    setError(null);
    try {
      await apiFetch<LoginResponse>("/api/v1/admin/auth/login", { json: { email, password } });
      setPassword("");
      router.replace(safeNext(params.get("next")));
    } catch (err) {
      setError(loginError(err));
      setPassword("");
      setBusy(false);
    }
  }

  const invalid = error !== null;

  return (
    <form onSubmit={onSubmit} noValidate className="flex flex-col gap-4 rounded-xl border border-line bg-surface p-6">
      <ErrorBanner message={error} />
      <div className="flex flex-col gap-1.5">
        <label htmlFor="email" className="text-[13px] font-medium text-ink-soft">
          Email
        </label>
        <input
          id="email"
          type="email"
          autoComplete="username"
          required
          autoFocus
          value={email}
          disabled={busy}
          aria-invalid={invalid}
          onChange={(e) => setEmail(e.target.value)}
          placeholder="you@company.com"
          className={cn(inputClass, FIELD, invalid && "border-err/60")}
        />
      </div>
      <div className="flex flex-col gap-1.5">
        <div className="flex items-baseline gap-2">
          <label htmlFor="password" className="text-[13px] font-medium text-ink-soft">
            Password
          </label>
          <span className="ml-auto text-xs text-ink-faint">Forgot it? A super admin can reset it.</span>
        </div>
        <PasswordInput
          id="password"
          autoComplete="current-password"
          required
          value={password}
          disabled={busy}
          aria-invalid={invalid}
          onChange={(e) => setPassword(e.target.value)}
          inputClassName={cn(FIELD, invalid && "border-err/60")}
        />
      </div>
      <button
        type="submit"
        disabled={busy || !email || !password}
        className="mt-1 flex min-h-10 items-center justify-center gap-2 rounded-lg bg-accent px-4 text-sm font-medium text-white transition-colors hover:bg-accent-hover disabled:cursor-not-allowed disabled:opacity-60"
      >
        {busy ? <span aria-hidden className="size-3.5 animate-spin rounded-full border-2 border-white/35 border-t-white" /> : null}
        {busy ? "Signing in…" : "Sign in"}
      </button>
    </form>
  );
}
