import { Suspense } from "react";

import { LogoMark } from "@/components/shell/Logo";
import { LoginForm } from "@/features/auth/LoginForm";

export const metadata = { title: "Sign in" };

export default function LoginPage() {
  return (
    <main className="grid min-h-screen place-items-center bg-canvas px-5 py-12">
      <div className="flex w-full max-w-[380px] flex-col gap-7">
        <div className="flex flex-col items-center gap-3 text-center">
          <LogoMark size={40} />
          <div className="flex flex-col gap-1">
            <h1 className="text-[22px] font-semibold tracking-[-0.015em]">Sign in to OBLIX</h1>
            <p className="text-[13px] text-ink-subtle">Supplier connections and credentials for your clients</p>
          </div>
        </div>
        <Suspense fallback={null}>
          <LoginForm />
        </Suspense>
        <p className="text-center text-xs text-ink-subtle">Authorized administrators only. Five failed attempts lock the account for 15 minutes.</p>
      </div>
    </main>
  );
}
