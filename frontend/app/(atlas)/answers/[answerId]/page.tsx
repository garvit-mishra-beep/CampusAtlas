"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { Quote } from "lucide-react";
import { AnswerHeader } from "@/components/answer/answer-header";
import { AnswerCanvas } from "@/components/answer/answer-canvas";
import { EvidenceRail } from "@/components/answer/evidence-rail";
import { RefusalPanel } from "@/components/answer/refusal-panel";
import { EmptyState } from "@/components/feedback/empty-state";
import { Sheet, SheetContent, SheetHeader, SheetTitle, SheetBody, SheetTrigger } from "@/components/ui/sheet";
import { useAnswersStore } from "@/lib/answers/answers-store";
import { useBindingStore } from "@/lib/stores/binding-store";
import { AskBar } from "@/components/ask/ask-bar";
import { useAsk } from "@/lib/answers/use-ask";

/**
 * Answer view — the answer as a verifiable document. Desktop: a measured reading
 * column beside the persistent Evidence Rail. Mobile: the rail is a peel-up sheet
 * behind a "Sources (n)" bar, so verification is one thumb-tap away and the sources
 * stay one gesture from the claim.
 */
export default function AnswerPage() {
  const params = useParams<{ answerId: string }>();
  const answerId = params.answerId;
  const getAnswer = useAnswersStore((s) => s.getAnswer);
  const clearBinding = useBindingStore((s) => s.clear);
  const { ask, isAsking } = useAsk();

  const [mounted, setMounted] = useState(false);
  useEffect(() => setMounted(true), []);
  useEffect(() => () => clearBinding(), [clearBinding, answerId]);

  const answer = getAnswer(answerId);

  if (!mounted) {
    return <div className="mx-auto max-w-2xl px-6 py-10 text-sm text-fg-subtle">Loading…</div>;
  }

  if (!answer) {
    return (
      <div className="mx-auto max-w-2xl px-6 py-16">
        <EmptyState
          title="This answer isn't available"
          description="It may have been cleared, or it was created on another device. Ask the question again to get a fresh, current answer."
        />
      </div>
    );
  }

  if (answer.refused) {
    return (
      <div className="mx-auto max-w-2xl px-6 py-10">
        <RefusalPanel query={answer.query} />
        <div className="mt-8">
          <AskBar onSubmit={(q) => ask({ query: q })} busy={isAsking} placeholder="Try rephrasing…" />
        </div>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-6xl px-6 py-8 lg:grid lg:grid-cols-[minmax(0,1fr)_360px] lg:gap-10">
      <div className="min-w-0">
        <AnswerHeader answer={answer} />
        <div className="mt-6">
          <AnswerCanvas answer={answer} />
        </div>

        {/* Mobile: summon the Evidence Rail as a peel-up sheet. */}
        <div className="mt-8 lg:hidden">
          <Sheet>
            <SheetTrigger className="flex w-full items-center justify-center gap-2 rounded-[var(--radius-md)] border border-line-strong bg-surface py-3 text-sm font-medium text-fg focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring">
              <Quote className="size-4" aria-hidden />
              Sources ({answer.sources.length})
            </SheetTrigger>
            <SheetContent side="bottom">
              <SheetHeader>
                <SheetTitle>Sources</SheetTitle>
              </SheetHeader>
              <SheetBody>
                <EvidenceRail sources={answer.sources} />
              </SheetBody>
            </SheetContent>
          </Sheet>
        </div>

        <div className="mt-10 border-t border-line pt-6">
          <p className="mb-2 text-xs font-medium uppercase tracking-wide text-fg-subtle">
            Ask a follow-up
          </p>
          <AskBar onSubmit={(q) => ask({ query: q })} busy={isAsking} placeholder="Ask a related question…" />
        </div>
      </div>

      {/* Desktop: the persistent Evidence Rail. */}
      <div className="hidden lg:block">
        <div className="sticky top-20">
          <EvidenceRail sources={answer.sources} />
        </div>
      </div>
    </div>
  );
}
