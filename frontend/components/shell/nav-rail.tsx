"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { NAV_ITEMS } from "@/components/shell/nav-items";
import { cn } from "@/lib/utils/cn";

/**
 * NavRail — the reading surface's slim, calm desktop navigation (≥md). Icon+label
 * items (never icon-only), current location marked by weight + colour. Consistent
 * across every reading page (navigation-consistency).
 */
import { usePermissions } from "@/hooks/use-permissions";
import { UploadCloud, ShieldCheck } from "lucide-react";

export function NavRail() {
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
    <nav aria-label="Primary" className="flex flex-col gap-1 p-3">
      {items.map(({ href, label, icon: Icon }) => {
        const active = pathname === href || pathname.startsWith(`${href}/`);
        return (
          <Link
            key={href}
            href={href}
            aria-current={active ? "page" : undefined}
            className={cn(
              "flex items-center gap-3 rounded-[var(--radius-md)] px-3 py-2 text-sm transition-colors",
              "focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring",
              active
                ? "bg-surface-hover font-medium text-fg"
                : "text-fg-muted hover:bg-surface-hover hover:text-fg",
            )}
          >
            <Icon className="size-4 shrink-0" aria-hidden />
            {label}
          </Link>
        );
      })}
    </nav>
  );
}
