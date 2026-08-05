"use client";

import type { AnswerView } from "@/lib/domain/types";
import type { LearnMode } from "@/lib/learn/use-learn";
import { AnswerCanvas } from "@/components/answer/answer-canvas";
import { EvidenceRail } from "@/components/answer/evidence-rail";
import { CopyCitationButton } from "@/components/answer/copy-citation-button";
import { GroundingIndicator } from "@/components/trust/grounding-indicator";
import { SegmentedControl } from "@/components/ui/segmented-control";
import { Spinner } from "@/components/ui/spinner";
import { Alert } from "@/components/ui/alert";

/**
 * ConceptExplainer — a grounded, cited explanation of a concept, with a mode toggle
 * between a fuller explanation and a plain-language "simpler" take (both real
 * backend response modes). Reuses the answer canvas + evidence rail so a learner
 * verifies exactly as they would any answer — trust matters more, not less, when
 * you're learning something for the first time.
 */
const MODES: { value: LearnMode; label: string }[] = [
  { value: "explain", label: "Explain" },
  { value: "simplify", label: "Simpler" },
];

export function ConceptExplainer({
  answer,
  mode,
  onModeChange,
  isPending,
}: {
  answer: AnswerView;
  mode: LearnMode;
  onModeChange: (mode: LearnMode) => void;
  isPending?: boolean;
}) {
  if (answer.refused) {
    return (
      <Alert variant="warning" title="Not in the university record">
        CampusAtlas doesn&apos;t have a governed source that explains this yet. Try a different phrasing
        or a related term.
      </Alert>
    );
  }

  return (
    <section className="flex flex-col gap-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <SegmentedControl
            ariaLabel="Explanation depth"
            options={MODES}
            value={mode}
            onChange={onModeChange}
          />
          {isPending ? <Spinner className="size-4 text-fg-subtle" label="Re-explaining" /> : null}
        </div>
        <div className="flex items-center gap-3">
          <GroundingIndicator score={answer.groundingScore} />
          <CopyCitationButton answer={answer} />
        </div>
      </div>

      <div className="lg:grid lg:grid-cols-[minmax(0,1fr)_320px] lg:gap-8">
        <div className="min-w-0" aria-busy={isPending}>
          <AnswerCanvas answer={answer} />
        </div>
        <div className="mt-8 lg:mt-0">
          <div className="lg:sticky lg:top-20">
            <EvidenceRail sources={answer.sources} />
          </div>
        </div>
      </div>
    </section>
  );
}
