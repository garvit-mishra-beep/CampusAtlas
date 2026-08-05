import { Bookmark, Clock, GraduationCap, Search } from "lucide-react";
import type { LucideIcon } from "lucide-react";

/** Primary reading-surface destinations — shared by the desktop rail and mobile
 *  bottom nav (kept to ≤5 items). */
export const NAV_ITEMS: { href: string; label: string; icon: LucideIcon }[] = [
  { href: "/ask", label: "Ask", icon: Search },
  { href: "/learn", label: "Learn", icon: GraduationCap },
  { href: "/history", label: "History", icon: Clock },
  { href: "/bookmarks", label: "Bookmarks", icon: Bookmark },
];
