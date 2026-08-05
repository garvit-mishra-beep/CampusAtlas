import Link from "next/link";

/**
 * 404. Calm, branded, with a clear path back — never a dead end (UX Guidelines §12).
 */
export default function NotFound() {
  return (
    <main
      id="main"
      className="mx-auto flex min-h-dvh max-w-md flex-col items-center justify-center gap-4 px-6 text-center"
    >
      <p className="font-mono text-sm text-fg-subtle">404</p>
      <h1 className="font-record text-h2 text-fg">This page isn&apos;t in the record</h1>
      <p className="text-body text-fg-muted">
        The page you followed doesn&apos;t exist or has moved.
      </p>
      <Link
        href="/"
        className="inline-flex min-h-11 items-center rounded-[var(--radius-sm)] bg-accent px-4 text-sm font-medium text-fg-on-accent transition-colors hover:bg-accent-hover focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
      >
        Back to CampusAtlas
      </Link>
    </main>
  );
}
