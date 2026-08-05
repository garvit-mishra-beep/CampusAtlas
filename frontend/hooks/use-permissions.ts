"use client";

import { useAuth } from "@/lib/auth/auth-provider";
import { type UserRole, ROLE_PERMISSIONS } from "@/lib/auth/session";

/**
 * usePermissions — a convenient hook to check access rules in components.
 * Derives dynamic capabilities directly from the authenticated Actor's role.
 */
export function usePermissions() {
  const { actor } = useAuth();
  const role: UserRole = actor?.role ?? "student";

  const permissions = ROLE_PERMISSIONS[role] || [];

  const hasPermission = (permission: string) => {
    return permissions.includes(permission);
  };

  return {
    role,
    permissions,
    hasPermission,
    isStudent: role === "student",
    isTeacher: role === "teacher",
    isAdmin: role === "admin",
    isSuperAdmin: role === "super_admin",
  };
}
