"use client";

import { useMemo } from "react";
import type { AnswerView } from "@/lib/domain/types";
import { parseAnswerSegments } from "@/lib/domain/map";
import { CitationChip } from "@/components/trust/citation-chip";
import { useBindingStore } from "@/lib/stores/binding-store";

/**
 * AnswerCanvas — renders the answer as a document (serif, measured column). Inline
 * `[n]` markers become CitationChips bound to their source: hovering/focusing a
 * chip lights the matching SourceCard in the rail (and vice-versa) via the binding
 * bus. Paragraphs preserve the answer's structure. No per-sentence grounding is
 * shown here because /chat doesn't provide it — we never fabricate a binding.
 */
export function AnswerCanvas({
  answer,
  onActivateSource,
}: {
  answer: AnswerView;
  onActivateSource?: (sourceId: string) => void;
}) {
  const focusedSourceId = useBindingStore((s) => s.focusedSourceId);
  const focusSource = useBindingStore((s) => s.focusSource);

  const paragraphs = useMemo(() => {
    return answer.answerText.split(/\n{2,}/).map((p) => p.trim()).filter(Boolean);
  }, [answer.answerText]);

  return (
    <article className="measure font-record text-answer leading-relaxed text-fg">
      {paragraphs.map((para, pIdx) => {
        const segments = parseAnswerSegments(para, answer.sources.length);
        return (
          <p key={pIdx} className={pIdx > 0 ? "mt-4" : undefined}>
            {segments.map((seg, sIdx) => {
              if (seg.kind === "text") return <span key={sIdx}>{seg.text}</span>;
              const source = answer.sources[seg.sourceIndex];
              if (!source) return <span key={sIdx}>[{seg.marker}]</span>;
              return (
                <CitationChip
                  key={sIdx}
                  count={seg.marker}
                  bound={focusedSourceId === source.id}
                  label={`Source ${seg.marker}: ${source.documentTitle}`}
                  onActivate={() => onActivateSource?.(source.id)}
                  onFocusSource={() => focusSource(source.id)}
                  onBlurSource={() => focusSource(null)}
                />
              );
            })}
          </p>
        );
      })}
    </article>
  );
}
