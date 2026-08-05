import { RouteGuard } from "@/lib/auth/route-guard";
import { TopBar } from "@/components/shell/top-bar";
import { NavRail } from "@/components/shell/nav-rail";
import { BottomNav } from "@/components/shell/bottom-nav";
import { CommandBar } from "@/components/system/command-bar";

/**
 * The reading-surface (Atlas) shell. Auth-gated: unauthenticated users are sent to
 * sign-in. Desktop shows a slim left rail; mobile a bottom nav. The main region is
 * the focus-on-route-change target and where the answer document lives.
 */
export default function AtlasLayout({ children }: { children: React.ReactNode }) {
  return (
    <RouteGuard
      fallback={
        <div className="flex min-h-dvh items-center justify-center text-sm text-fg-subtle">
          Loading CampusAtlas…
        </div>
      }
    >
      <div className="flex min-h-dvh flex-col">
        <TopBar />
        <div className="flex flex-1">
          <aside className="hidden w-56 shrink-0 border-r border-line md:block">
            <div className="sticky top-14">
              <NavRail />
            </div>
          </aside>
          <main id="main" className="min-w-0 flex-1 pb-20 md:pb-0">
            {children}
          </main>
        </div>
        <BottomNav />
        <CommandBar />
      </div>
    </RouteGuard>
  );
}
