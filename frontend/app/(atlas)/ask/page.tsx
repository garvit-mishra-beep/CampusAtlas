"use client";

import { useMemo, useState } from "react";
import { Search } from "lucide-react";
import { AskBar } from "@/components/ask/ask-bar";
import { ResponseControls } from "@/components/ask/response-controls";
import { AnswerList } from "@/components/answer/answer-list";
import { EmptyState } from "@/components/feedback/empty-state";
import { ErrorState } from "@/components/feedback/error-state";
import { useAsk } from "@/lib/answers/use-ask";
import { useAnswersStore } from "@/lib/answers/answers-store";
import { useHydrated } from "@/lib/hooks/use-hydrated";
import { Skeleton } from "@/components/ui/skeleton";
import type { Language, ResponseMode } from "@/lib/api/types";

/**
 * Ask (home) — the front door. A focused query bar and recent answers. Submitting
 * composes an answer and navigates to its permalink. First-run shows example-shaped
 * guidance rather than a blank void.
 */
export default function AskPage() {
  const { ask, isAsking, error, reset } = useAsk();
  const [mode, setMode] = useState<ResponseMode>("answer");
  const [language, setLanguage] = useState<Language>("en");
  const hydrated = useHydrated();
  const byId = useAnswersStore((s) => s.byId);
  const order = useAnswersStore((s) => s.order);
  const recents = useMemo(() => order.slice(0, 5).map((id) => byId[id]).filter(Boolean), [order, byId]);

  return (
    <div className="mx-auto flex max-w-2xl flex-col gap-8 px-6 py-10">
      <div className="flex flex-col gap-3">
        <h1 className="font-record text-h1 font-semibold tracking-tight text-fg">
          What do you need to know?
        </h1>
        <p className="measure text-body text-fg-muted">
          Ask in plain language. CampusAtlas answers from official university documents and shows the
          source beside every claim.
        </p>
        <AskBar onSubmit={(q) => ask({ query: q, mode, language })} busy={isAsking} autoFocus />
        <ResponseControls
          mode={mode}
          language={language}
          onModeChange={setMode}
          onLanguageChange={setLanguage}
        />
        {error ? (
          <ErrorState
            title="Couldn't get an answer"
            description={error instanceof Error ? error.message : "Something interrupted this."}
            onRetry={reset}
          />
        ) : null}
      </div>

      <section className="flex flex-col gap-3">
        <h2 className="text-xs font-medium uppercase tracking-wide text-fg-subtle">Recent</h2>
        {!hydrated ? (
          <Skeleton className="h-24 w-full" />
        ) : recents.length > 0 ? (
          <AnswerList answers={recents} />
        ) : (
          <EmptyState
            icon={Search}
            title="Your answers will appear here"
            description="Try asking about attendance requirements, exam eligibility, or a deadline. Every answer is saved so you can return to it."
          />
        )}
      </section>
    </div>
  );
}
