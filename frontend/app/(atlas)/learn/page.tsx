"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import { GraduationCap } from "lucide-react";
import { AskBar } from "@/components/ask/ask-bar";
import { ConceptExplainer } from "@/components/learn/concept-explainer";
import { EmptyState } from "@/components/feedback/empty-state";
import { ErrorState } from "@/components/feedback/error-state";
import { Skeleton } from "@/components/ui/skeleton";
import { useLearn, type LearnMode } from "@/lib/learn/use-learn";
import { useLearnStore } from "@/lib/learn/learn-store";
import { useHydrated } from "@/lib/hooks/use-hydrated";
import { formatDate } from "@/lib/utils/format";

/**
 * Atlas Learn — a grounded study surface. Explain a concept from the governed
 * corpus, toggle between a fuller explanation and a plain-language version, and
 * build up a record of what you've studied. Everything is cited: learning here
 * means understanding the institution's own words, not an AI's paraphrase.
 *
 * (Quizzes, flashcards, and a prerequisite graph are specified for the backend in
 * docs/frontend/ATLAS_LEARN_BACKEND_API_SPEC.md; they are not faked here.)
 */
export default function LearnPage() {
  const { explain, result, isPending, error, reset } = useLearn();
  const [concept, setConcept] = useState("");
  const [mode, setMode] = useState<LearnMode>("explain");
  const hydrated = useHydrated();
  const byId = useLearnStore((s) => s.byId);
  const order = useLearnStore((s) => s.order);
  const studied = useMemo(() => order.slice(0, 8).map((id) => byId[id]).filter(Boolean), [order, byId]);

  const onSubmit = (c: string) => {
    setConcept(c);
    setMode("explain");
    explain(c, "explain");
  };

  const onModeChange = (m: LearnMode) => {
    setMode(m);
    if (concept) explain(concept, m);
  };

  return (
    <div className="mx-auto flex max-w-4xl flex-col gap-8 px-6 py-10">
      <div className="flex flex-col gap-3">
        <h1 className="font-record text-h1 font-semibold tracking-tight text-fg">Learn</h1>
        <p className="measure text-body text-fg-muted">
          Explain a concept, rule, or term in your own words — CampusAtlas explains it from official
          documents, and you can always simplify or verify the source.
        </p>
        <AskBar
          onSubmit={onSubmit}
          busy={isPending}
          autoFocus
          placeholder="Explain a concept — e.g. “academic probation”…"
        />
        {error ? (
          <ErrorState
            title="Couldn't explain that"
            description={error instanceof Error ? error.message : "Something interrupted this."}
            onRetry={reset}
          />
        ) : null}
      </div>

      {concept && !error ? (
        result ? (
          <ConceptExplainer answer={result} mode={mode} onModeChange={onModeChange} isPending={isPending} />
        ) : (
          <div className="flex flex-col gap-3">
            <Skeleton className="h-6 w-2/3" />
            <Skeleton className="h-4 w-full" />
            <Skeleton className="h-4 w-11/12" />
          </div>
        )
      ) : null}

      <section className="flex flex-col gap-3">
        <h2 className="text-xs font-medium uppercase tracking-wide text-fg-subtle">Recently studied</h2>
        {!hydrated ? (
          <Skeleton className="h-24 w-full" />
        ) : studied.length > 0 ? (
          <ul className="flex flex-wrap gap-2">
            {studied.map((entry) => (
              <li key={entry.id}>
                <button
                  type="button"
                  onClick={() => onSubmit(entry.concept)}
                  className="rounded-[var(--radius-md)] border border-line bg-surface px-3 py-1.5 text-sm text-fg-muted transition-colors hover:border-accent hover:text-fg focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
                  title={`Studied ${formatDate(entry.createdAt)}`}
                >
                  {entry.concept}
                </button>
              </li>
            ))}
          </ul>
        ) : (
          <EmptyState
            icon={GraduationCap}
            title="Nothing studied yet"
            description="Explain your first concept above. Each explanation is grounded in official documents and saved here."
          />
        )}
      </section>

      <p className="text-xs text-fg-subtle">
        Looking for practice questions?{" "}
        <Link href="/ask" className="text-accent hover:underline">
          Ask a specific question
        </Link>{" "}
        — quizzes and flashcards are coming once the study endpoints ship.
      </p>
    </div>
  );
}
