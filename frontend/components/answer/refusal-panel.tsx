import { Ban as Prohibit } from "lucide-react";
import { cn } from "@/lib/utils/cn";

/**
 * RefusalPanel — the dignified "no governed source" state, rendered as a first-class
 * answer (not an error). Warm but firm; explains the corpus boundary and never
 * fabricates. This state IS the product's integrity made visible (UX Guidelines §12).
 */
export function RefusalPanel({
  query,
  className,
}: {
  query: string;
  className?: string;
}) {
  return (
    <section
      aria-label="No governed source"
      className={cn(
        "measure rounded-[var(--radius-lg)] border border-line bg-surface p-6",
        className,
      )}
    >
      <span className="mb-3 flex size-10 items-center justify-center rounded-full bg-surface-sunken text-fg-subtle">
        <Prohibit className="size-5" aria-hidden />
      </span>
      <h1 className="font-record text-h2 font-semibold text-fg">Not in the university record</h1>
      <p className="mt-2 text-body text-fg-muted">
        CampusAtlas doesn&apos;t have a governed source that answers this, so it won&apos;t guess.
        You could rephrase the question, or contact the office that owns this area directly.
      </p>
      {query ? (
        <p className="mt-4 rounded-[var(--radius-md)] bg-surface-sunken p-3 font-record text-sm text-fg-muted">
          &ldquo;{query}&rdquo;
        </p>
      ) : null}
    </section>
  );
}
