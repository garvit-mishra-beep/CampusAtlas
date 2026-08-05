"use client";

import Link from "next/link";
import { LogOut, Search } from "lucide-react";
import { useAuth } from "@/lib/auth/auth-provider";
import { useUiStore } from "@/lib/stores/ui-store";
import { Kbd } from "@/components/ui/kbd";
import { ThemeToggle } from "@/components/system/theme-toggle";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";

/**
 * TopBar — the reading surface's header. Carries the wordmark, theme toggle, and
 * the account menu (with sign-out spatially separated as a destructive-ish action).
 * The current actor is always legible so a user knows who they're acting as.
 */
export function TopBar() {
  const { actor, signOut } = useAuth();
  const openCommandBar = useUiStore((s) => s.openCommandBar);
  const initial = actor?.name?.charAt(0)?.toUpperCase() ?? "?";

  return (
    <header className="flex h-14 items-center justify-between border-b border-line px-4">
      <Link
        href="/ask"
        className="font-record text-lg font-semibold tracking-tight text-fg focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
      >
        CampusAtlas
      </Link>

      <div className="flex items-center gap-1">
        <button
          type="button"
          onClick={openCommandBar}
          className="mr-1 hidden items-center gap-2 rounded-[var(--radius-md)] border border-line bg-surface-sunken px-3 py-1.5 text-sm text-fg-subtle transition-colors hover:text-fg sm:inline-flex"
        >
          <Search className="size-4" aria-hidden />
          Search
          <Kbd>⌘K</Kbd>
        </button>
        <ThemeToggle />
        <DropdownMenu>
          <DropdownMenuTrigger
            aria-label="Account"
            className="inline-flex size-9 items-center justify-center rounded-full bg-accent-weak text-sm font-medium text-accent focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
          >
            {initial}
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end">
            <DropdownMenuLabel>{actor?.name ?? "Signed out"}</DropdownMenuLabel>
            <DropdownMenuItem asChild>
              <Link href="/settings">Settings</Link>
            </DropdownMenuItem>
            <DropdownMenuSeparator />
            <DropdownMenuItem danger onSelect={() => signOut()}>
              <LogOut className="size-4" aria-hidden />
              Sign out
            </DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      </div>
    </header>
  );
}
