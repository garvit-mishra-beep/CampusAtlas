"use client";

import Link from "next/link";
import { ChevronRight } from "lucide-react";
import type { AnswerView } from "@/lib/domain/types";
import { EvidenceBadge } from "@/components/trust/evidence-badge";
import { GroundingIndicator } from "@/components/trust/grounding-indicator";
import { formatDate } from "@/lib/utils/format";

/**
 * AnswerList — durable answers as scannable rows (recents, history, bookmarks).
 * Each row carries its provenance furniture (grounding coverage, source count) so a
 * list of answers is as legible about trust as a single one.
 */
export function AnswerList({ answers }: { answers: AnswerView[] }) {
  return (
    <ul className="flex flex-col divide-y divide-line rounded-[var(--radius-lg)] border border-line">
      {answers.map((a) => (
        <li key={a.id}>
          <Link
            href={`/answers/${a.id}`}
            className="flex items-center gap-3 p-4 transition-colors hover:bg-surface-hover focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-ring"
          >
            <div className="min-w-0 flex-1">
              <p className="truncate font-record text-body font-medium text-fg">{a.query}</p>
              <div className="mt-1 flex flex-wrap items-center gap-3">
                {a.refused ? (
                  <span className="text-xs text-fg-subtle">Not in the record</span>
                ) : (
                  <GroundingIndicator score={a.groundingScore} showBar={false} />
                )}
                <EvidenceBadge count={a.sources.length} />
                <span className="font-mono text-xs text-fg-subtle">{formatDate(a.createdAt)}</span>
              </div>
            </div>
            <ChevronRight className="size-4 shrink-0 text-fg-subtle" aria-hidden />
          </Link>
        </li>
      ))}
    </ul>
  );
}
