"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/lib/auth/auth-provider";

/**
 * RouteGuard — gates a subtree on authentication (and optionally the admin role).
 * Renders a stable fallback while auth is resolving (no flash), redirects the
 * unauthenticated to sign-in, and — critically — never *is* the security boundary:
 * the server re-authorises every request regardless. This only decides what the
 * client renders, honestly.
 */
import { type UserRole } from "@/lib/auth/session";

/**
 * RouteGuard — gates a subtree on authentication (and optionally the admin role).
 * Renders a stable fallback while auth is resolving (no flash), redirects the
 * unauthenticated to sign-in, and decides what the client renders.
 */
export function RouteGuard({
  children,
  requireAdmin = false,
  allowedRoles,
  redirectTo = "/sign-in",
  fallback = null,
}: {
  children: React.ReactNode;
  requireAdmin?: boolean;
  allowedRoles?: UserRole[];
  redirectTo?: string;
  fallback?: React.ReactNode;
}) {
  const { status, actor } = useAuth();
  const router = useRouter();

  let denied = status === "unauthenticated";
  if (actor != null) {
    if (requireAdmin && !actor.isAdmin) {
      denied = true;
    }
    if (allowedRoles && !allowedRoles.includes(actor.role)) {
      denied = true;
    }
  }

  useEffect(() => {
    if (status === "unauthenticated") {
      router.replace(redirectTo);
    }
  }, [status, router, redirectTo]);

  if (status === "loading") return <>{fallback}</>;
  if (denied) return <>{fallback}</>;
  return <>{children}</>;
}
