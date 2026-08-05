import { cn } from "@/lib/utils/cn";

/**
 * Spinner — an indeterminate progress indicator for in-flight actions. Decorative
 * to assistive tech (the surrounding control carries the aria-busy / label). Uses
 * `currentColor` so it inherits the button/text colour it sits in.
 */
export function Spinner({ className, label }: { className?: string; label?: string }) {
  return (
    <span role={label ? "status" : undefined} aria-label={label} className="contents">
      <svg
        className={cn("animate-spin", className)}
        viewBox="0 0 24 24"
        fill="none"
        aria-hidden={label ? undefined : true}
      >
        <circle cx="12" cy="12" r="9" stroke="currentColor" strokeOpacity="0.25" strokeWidth="3" />
        <path
          d="M21 12a9 9 0 0 0-9-9"
          stroke="currentColor"
          strokeWidth="3"
          strokeLinecap="round"
        />
      </svg>
    </span>
  );
}
