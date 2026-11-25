import { Suspense } from "react";

import { LoginForm } from "@/features/auth/LoginForm";

export const metadata = { title: "Sign in" };

export default function LoginPage() {
  return (
    <div className="grid min-h-screen place-items-center bg-ink-950 px-4">
      <div className="w-full max-w-sm">
        <div className="mb-8 flex flex-col items-center text-center">
          <span className="grid size-12 place-items-center rounded-xl bg-ink-800 ring-1 ring-core-500/40">
            <span className="size-5 rounded-full border-[3px] border-core-400" />
          </span>
          <h1 className="mt-4 text-lg font-semibold tracking-[0.3em] text-white">OBLIX</h1>
          <p className="text-xs text-slate-500">The Hidden Core</p>
        </div>
        <div className="rounded-xl border border-ink-800 bg-ink-900/60 p-6 shadow-xl">
          <Suspense fallback={null}>
            <LoginForm />
          </Suspense>
        </div>
        <p className="mt-6 text-center text-[11px] text-slate-600">Authorized administrators only.</p>
      </div>
    </div>
  );
}
