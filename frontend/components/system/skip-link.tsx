/**
 * Skip-to-content link — visually hidden until focused, then the first tab stop.
 * Lets keyboard users jump past chrome straight to the main region (WCAG).
 */
export function SkipLink() {
  return (
    <a
      href="#main"
      className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-[100] focus:rounded-[var(--radius-md)] focus:bg-surface focus:px-4 focus:py-2 focus:text-fg focus:shadow-lg focus:outline-2 focus:outline-ring"
    >
      Skip to content
    </a>
  );
}
