"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { useState, type FormEvent } from "react";

import { apiFetch, errorMessage } from "@/lib/api";
import type { LoginResponse } from "@/types/auth";

function safeNext(value: string | null): string {
  // Only allow same-site relative paths (prevents open redirects).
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
      setPassword("");
      router.replace(safeNext(params.get("next")));
    } catch (err) {
      setError(errorMessage(err, "Sign-in failed."));
      setBusy(false);
    }
  }

  return (
    <form onSubmit={onSubmit} className="space-y-4" noValidate>
      <div>
        <label htmlFor="email" className="block text-xs font-medium text-ink-faint">
          Email
        </label>
        <input
          id="email"
          type="email"
          autoComplete="username"
          required
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          className="mt-1 w-full rounded-md border border-line-strong bg-surface px-3 py-2 text-sm text-white outline-none placeholder:text-ink-soft focus:border-accent focus:ring-1 focus:ring-accent/40"
          placeholder="you@company.com"
        />
      </div>
      <div>
        <label htmlFor="password" className="block text-xs font-medium text-ink-faint">
          Password
        </label>
        <input
          id="password"
          type="password"
          autoComplete="current-password"
          required
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          className="mt-1 w-full rounded-md border border-line-strong bg-surface px-3 py-2 text-sm text-white outline-none focus:border-accent focus:ring-1 focus:ring-accent/40"
        />
      </div>
      {error ? (
        <p role="alert" className="rounded-md bg-err/10 px-3 py-2 text-sm text-err-text">
          {error}
        </p>
      ) : null}
      <button
        type="submit"
        disabled={busy || !email || !password}
        className="w-full rounded-md bg-accent px-3 py-2 text-sm font-medium text-white transition-colors hover:bg-accent disabled:cursor-not-allowed disabled:opacity-50"
      >
        {busy ? "Signing in…" : "Sign in"}
      </button>
    </form>
  );
}
