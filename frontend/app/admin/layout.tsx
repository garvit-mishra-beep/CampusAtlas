'use client';

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useSessionStore } from "@/lib/sessionStore";
import Link from "next/link";

const ADMIN_NAV = [
  { href: "/admin", label: "Overview" },
  { href: "/admin/documents", label: "Documents" },
  { href: "/admin/upload", label: "Upload" },
  { href: "/admin/system", label: "System" },
];

export default function AdminLayout({ children }: { children: React.ReactNode }) {
  const { user } = useSessionStore();
  const router = useRouter();
  const isAuthed = useSessionStore((s) => s.isAuthenticated());
  const isAdmin = useSessionStore((s) => s.isAdmin());

  useEffect(() => {
    if (!isAuthed || !isAdmin) {
      router.replace("/login?reason=unauthorized");
    }
  }, [isAuthed, isAdmin, router]);

  if (!isAuthed) {
    return null;
  }

  return (
    <div className="flex min-h-screen flex-col">
      <header className="border-b border-neutral-200 bg-white px-6 py-3">
        <div className="mx-auto flex max-w-6xl items-center justify-between">
          <div className="flex items-center gap-6">
            <span className="text-sm font-semibold text-neutral-900">
              CampusAtlas — Admin
            </span>
            <nav aria-label="Admin navigation">
              <ul className="flex gap-1">
                {ADMIN_NAV.map(({ href, label }) => (
                  <li key={href}>
                    <Link
                      href={href}
                      className={`rounded px-3 py-1.5 text-sm transition-colors ${
                        typeof window !== "undefined" && window.location.pathname === href
                          ? "bg-neutral-100 font-medium text-neutral-900"
                          : "text-neutral-500 hover:text-neutral-800"
                      }`}
                    >
                      {label}
                    </Link>
                  </li>
                ))}
              </ul>
            </nav>
          </div>
          <Link
            href="/chat"
            className="text-xs text-neutral-400 hover:text-neutral-600"
          >
            ← Back to CampusAtlas
          </Link>
        </div>
      </header>
      <main className="flex-1 bg-neutral-50">
        <div className="mx-auto max-w-6xl px-6 py-8">{children}</div>
      </main>
    </div>
  );
}