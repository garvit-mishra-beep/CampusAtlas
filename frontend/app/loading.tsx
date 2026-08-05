/**
 * Route-level loading boundary. A calm, shape-matched skeleton (not a spinner) so
 * the layout never jumps when content arrives (CLS discipline). Purely decorative
 * to assistive tech.
 */
export default function Loading() {
  return (
    <main
      id="main"
      className="mx-auto flex min-h-dvh max-w-2xl flex-col gap-4 px-6 py-16"
      aria-hidden
    >
      <div className="h-8 w-2/3 animate-pulse rounded-[var(--radius-md)] bg-surface-hover" />
      <div className="h-4 w-full animate-pulse rounded-[var(--radius-sm)] bg-surface-hover" />
      <div className="h-4 w-11/12 animate-pulse rounded-[var(--radius-sm)] bg-surface-hover" />
      <div className="h-4 w-5/6 animate-pulse rounded-[var(--radius-sm)] bg-surface-hover" />
    </main>
  );
}
