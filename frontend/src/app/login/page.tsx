import { Suspense } from "react";

import { LogoMark } from "@/components/shell/Logo";
import { ThemeToggle } from "@/components/shell/ThemeToggle";
import { EnvironmentBadge } from "@/features/auth/EnvironmentBadge";
import { LoginForm } from "@/features/auth/LoginForm";
import { OrbitScene } from "@/features/auth/OrbitScene";

export const metadata = { title: "Sign in" };

export default function LoginPage() {
  return (
    <div className="relative flex min-h-screen flex-col overflow-hidden bg-canvas text-ink">
      <OrbitScene />

      <header className="relative flex flex-wrap items-center gap-3 px-6 py-5 sm:px-8">
        <span className="inline-flex items-center gap-2.5">
          <LogoMark size={22} />
          <span className="flex flex-col leading-tight">
            <span className="text-[13px] font-semibold tracking-[0.14em]">OBLIX</span>
            <span className="text-[11px] text-ink-subtle">The Hidden Core</span>
          </span>
        </span>
        <span className="ml-auto flex items-center gap-2">
          <EnvironmentBadge />
          <ThemeToggle />
        </span>
      </header>

      <main className="relative flex flex-1 items-center justify-center px-5 pt-6 pb-10">
        <div className="flex w-full max-w-[380px] flex-col gap-6">
          <div className="flex flex-col items-center gap-3.5 text-center">
            <span className="grid size-14 place-items-center rounded-full border border-line bg-canvas">
              <LogoMark size={30} />
            </span>
            <div className="flex flex-col gap-1.5">
              <h1 className="text-2xl leading-tight font-semibold tracking-[-0.02em]">Sign in to OBLIX</h1>
              <p className="text-sm text-ink-subtle">One core between your clients and their suppliers.</p>
            </div>
          </div>
          <Suspense fallback={null}>
            <LoginForm />
          </Suspense>
          <p className="text-center text-[12.5px] text-ink-subtle">Authorized administrators only. Every sign-in is written to the audit log.</p>
        </div>
      </main>

      <footer className="relative flex flex-wrap items-center gap-x-5 gap-y-2 px-6 py-4 text-xs text-ink-subtle sm:px-8">
        <span className="inline-flex items-center gap-1.5">
          <span className="size-[7px] rounded-full bg-accent" aria-hidden />
          Client apps
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="size-2 rounded-[2px] bg-ok" aria-hidden />
          Suppliers
        </span>
        <span className="inline-flex items-center gap-1.5">
          <LogoMark size={12} />
          OBLIX, in the middle of every call
        </span>
        <span className="font-mono text-ink-faint sm:ml-auto">Argon2id · session ends after 60 min idle · 5 failed attempts lock for 15 min</span>
      </footer>
    </div>
  );
}
