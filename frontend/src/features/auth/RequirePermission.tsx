"use client";

import type { ReactNode } from "react";

import { useAuth } from "@/features/auth/AuthProvider";

/** Renders children only if the admin holds the permission (UI hint; backend enforces). */
export function RequirePermission({
  permission,
  children,
  fallback = null,
}: {
  permission: string;
  children: ReactNode;
  fallback?: ReactNode;
}) {
  const { can } = useAuth();
  return can(permission) ? <>{children}</> : <>{fallback}</>;
}

export function NoAccess() {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-8 text-center">
      <p className="text-sm font-medium text-slate-900">You do not have access to this page.</p>
      <p className="mt-1 text-sm text-slate-500">Ask a super admin to grant the required role.</p>
    </div>
  );
}
