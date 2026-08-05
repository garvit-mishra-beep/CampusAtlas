"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { NAV_ITEMS } from "@/components/shell/nav-items";
import { cn } from "@/lib/utils/cn";

/**
 * BottomNav — the mobile (&lt;md) top-level navigation. ≤5 items, icon+label,
 * current location marked, safe-area padding for the gesture bar. Hidden on
 * desktop where the rail takes over (adaptive-navigation).
 */
import { usePermissions } from "@/hooks/use-permissions";
import { UploadCloud, ShieldCheck } from "lucide-react";

export function BottomNav() {
  const pathname = usePathname();
  const { isTeacher, isAdmin, isSuperAdmin } = usePermissions();

  const items = [...NAV_ITEMS];
  if (isTeacher) {
    items.push({ href: "/teacher", label: "Teacher Portal", icon: UploadCloud });
  }
  if (isAdmin || isSuperAdmin) {
    items.push({ href: "/admin", label: "Admin Portal", icon: ShieldCheck });
  }

  return (
    <nav
      aria-label="Primary"
      className="fixed inset-x-0 bottom-0 z-[20] flex border-t border-line bg-surface pb-[env(safe-area-inset-bottom)] md:hidden"
    >
      {items.map(({ href, label, icon: Icon }) => {
        const active = pathname === href || pathname.startsWith(`${href}/`);
        return (
          <Link
            key={href}
            href={href}
            aria-current={active ? "page" : undefined}
            className={cn(
              "flex flex-1 flex-col items-center justify-center gap-1 py-2 text-xs transition-colors",
              "focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-ring",
              active ? "font-medium text-accent" : "text-fg-subtle",
            )}
          >
            <Icon className="size-5" aria-hidden />
            {label}
          </Link>
        );
      })}
    </nav>
  );
}
