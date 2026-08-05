"use client";

import { useMemo } from "react";
import { Clock } from "lucide-react";
import { AnswerList } from "@/components/answer/answer-list";
import { EmptyState } from "@/components/feedback/empty-state";
import { Skeleton } from "@/components/ui/skeleton";
import { useAnswersStore } from "@/lib/answers/answers-store";
import { useHydrated } from "@/lib/hooks/use-hydrated";

/**
 * History — the user's durable past answers, most recent first. Answers persist
 * client-side, so this is genuinely re-openable across sessions and offline.
 */
export default function HistoryPage() {
  const hydrated = useHydrated();
  const byId = useAnswersStore((s) => s.byId);
  const order = useAnswersStore((s) => s.order);
  const answers = useMemo(() => order.map((id) => byId[id]).filter(Boolean), [order, byId]);

  return (
    <div className="mx-auto flex max-w-2xl flex-col gap-6 px-6 py-10">
      <h1 className="font-record text-h1 font-semibold tracking-tight text-fg">History</h1>
      {!hydrated ? (
        <Skeleton className="h-40 w-full" />
      ) : answers.length > 0 ? (
        <AnswerList answers={answers} />
      ) : (
        <EmptyState
          icon={Clock}
          title="No answers yet"
          description="Answers you get are saved here so you can return to them and re-check they're current."
        />
      )}
    </div>
  );
}
