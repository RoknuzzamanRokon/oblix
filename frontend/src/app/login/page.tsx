import { Suspense } from "react";

import { LoginForm } from "@/features/auth/LoginForm";

export const metadata = { title: "Sign in" };

export default function LoginPage() {
  return (
    <div className="grid min-h-screen place-items-center bg-canvas px-4">
      <div className="w-full max-w-sm">
        <div className="mb-8 flex flex-col items-center text-center">
          <span className="grid size-12 place-items-center rounded-xl bg-overlay ring-1 ring-accent/40">
            <span className="size-5 rounded-full border-[3px] border-accent" />
          </span>
          <h1 className="mt-4 text-lg font-semibold tracking-[0.3em] text-white">OBLIX</h1>
          <p className="text-xs text-ink-subtle">The Hidden Core</p>
        </div>
        <div className="rounded-xl border border-line bg-surface p-6 ">
          <Suspense fallback={null}>
            <LoginForm />
          </Suspense>
        </div>
        <p className="mt-6 text-center text-[11px] text-ink-soft">Authorized administrators only.</p>
      </div>
    </div>
  );
}
