"use client";

import { usePathname, useRouter } from "next/navigation";
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";

import { apiFetch, UNAUTHENTICATED_EVENT } from "@/lib/api";
import type { AdminMe } from "@/types/auth";

type AuthContextValue = {
  admin: AdminMe;
  can: (permission: string) => boolean;
  logout: () => Promise<void>;
  refresh: () => Promise<void>;
};

const AuthContext = createContext<AuthContextValue | null>(null);

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside <AuthProvider>.");
  return ctx;
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const [admin, setAdmin] = useState<AdminMe | null>(null);

  const toLogin = useCallback(() => {
    const next = pathname && pathname !== "/" ? `?next=${encodeURIComponent(pathname)}` : "";
    router.replace(`/login${next}`);
  }, [pathname, router]);

  const refresh = useCallback(async () => {
    try {
      setAdmin(await apiFetch<AdminMe>("/api/v1/admin/auth/me"));
    } catch {
      setAdmin(null);
      toLogin();
    }
  }, [toLogin]);

  useEffect(() => {
    // Initial session check against the backend (cookie is HttpOnly, so we must ask).
    // eslint-disable-next-line react-hooks/set-state-in-effect
    void refresh();
    // Run once on mount; later 401s arrive through the event below.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    const onUnauthenticated = () => {
      setAdmin(null);
      toLogin();
    };
    window.addEventListener(UNAUTHENTICATED_EVENT, onUnauthenticated);
    return () => window.removeEventListener(UNAUTHENTICATED_EVENT, onUnauthenticated);
  }, [toLogin]);

  const logout = useCallback(async () => {
    try {
      await apiFetch<void>("/api/v1/admin/auth/logout", { method: "POST" });
    } finally {
      setAdmin(null);
      router.replace("/login");
    }
  }, [router]);

  const value = useMemo<AuthContextValue | null>(() => {
    if (!admin) return null;
    const perms = new Set(admin.permissions);
    return { admin, can: (p) => perms.has(p), logout, refresh };
  }, [admin, logout, refresh]);

  if (!value) {
    return (
      <div className="grid min-h-screen place-items-center bg-ink-950">
        <p className="text-sm text-slate-400">Loading OBLIX…</p>
      </div>
    );
  }
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
