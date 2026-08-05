"use client";

import { Bookmark } from "lucide-react";
import type { AnswerView } from "@/lib/domain/types";
import { GroundingIndicator } from "@/components/trust/grounding-indicator";
import { EvidenceBadge } from "@/components/trust/evidence-badge";
import { CopyCitationButton } from "@/components/answer/copy-citation-button";
import { useAnswersStore } from "@/lib/answers/answers-store";
import { cn } from "@/lib/utils/cn";

/**
 * AnswerHeader — the query as a heading, plus the answer's trust furniture:
 * grounding coverage (a fact, not a confidence guess), the source count, and the
 * carry-away actions (copy-as-citation, bookmark). Refused answers omit the
 * grounding meter (there is no grounded content to measure).
 */
export function AnswerHeader({ answer }: { answer: AnswerView }) {
  const bookmarked = useAnswersStore((s) => Boolean(s.bookmarks[answer.id]));
  const toggleBookmark = useAnswersStore((s) => s.toggleBookmark);

  return (
    <header className="flex flex-col gap-3 border-b border-line pb-5">
      <h1 className="font-record text-h2 font-semibold leading-tight text-fg">{answer.query}</h1>

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-3">
          {!answer.refused ? <GroundingIndicator score={answer.groundingScore} /> : null}
          <EvidenceBadge count={answer.sources.length} />
        </div>

        <div className="flex items-center gap-2">
          {!answer.refused ? <CopyCitationButton answer={answer} /> : null}
          <button
            type="button"
            onClick={() => toggleBookmark(answer.id)}
            aria-pressed={bookmarked}
            aria-label={bookmarked ? "Remove bookmark" : "Bookmark this answer"}
            className={cn(
              "inline-flex size-9 items-center justify-center rounded-[var(--radius-sm)] transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring",
              bookmarked
                ? "bg-accent-weak text-accent"
                : "text-fg-subtle hover:bg-surface-hover hover:text-fg",
            )}
          >
            <Bookmark className={cn("size-4", bookmarked && "fill-current")} aria-hidden />
          </button>
        </div>
      </div>
    </header>
  );
}
