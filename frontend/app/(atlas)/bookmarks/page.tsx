"use client";

import { useMemo } from "react";
import { Bookmark } from "lucide-react";
import { AnswerList } from "@/components/answer/answer-list";
import { EmptyState } from "@/components/feedback/empty-state";
import { Skeleton } from "@/components/ui/skeleton";
import { useAnswersStore } from "@/lib/answers/answers-store";
import { useHydrated } from "@/lib/hooks/use-hydrated";

/**
 * Bookmarks — answers the user chose to keep. Bookmarked answers are exempt from
 * history trimming, so a saved answer stays available.
 */
export default function BookmarksPage() {
  const byId = useAnswersStore((s) => s.byId);
  const order = useAnswersStore((s) => s.order);
  const bookmarks = useAnswersStore((s) => s.bookmarks);
  const hydrated = useHydrated();
  const answers = useMemo(
    () => order.filter((id) => bookmarks[id]).map((id) => byId[id]).filter(Boolean),
    [order, byId, bookmarks],
  );

  return (
    <div className="mx-auto flex max-w-2xl flex-col gap-6 px-6 py-10">
      <h1 className="font-record text-h1 font-semibold tracking-tight text-fg">Bookmarks</h1>
      {!hydrated ? (
        <Skeleton className="h-40 w-full" />
      ) : answers.length > 0 ? (
        <AnswerList answers={answers} />
      ) : (
        <EmptyState
          icon={Bookmark}
          title="No bookmarks yet"
          description="Bookmark an answer from its page to keep it here for quick reference."
        />
      )}
    </div>
  );
}
