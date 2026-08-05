"use client";

import { useMutation } from "@tanstack/react-query";
import { askQuestion } from "@/lib/api/chat";
import { mapAskResponse } from "@/lib/domain/map";
import { useAuth } from "@/lib/auth/auth-provider";
import { useLearnStore } from "@/lib/learn/learn-store";
import { randomId } from "@/lib/utils/id";
import type { AnswerView } from "@/lib/domain/types";

/** Learn uses grounded generation in explain or simplify mode — both real backend
 *  response modes. "explain" goes deeper; "simplify" gives a plain-language take. */
export type LearnMode = "explain" | "simplify";

/**
 * useLearn — explain a concept from the governed corpus, grounded and cited. Unlike
 * Ask, the result renders inline (studying is iterative), and each explanation is
 * saved to the studied-concepts record. The same concept can be re-run in a
 * different mode ("simpler" / "deeper") to swap the explanation in place.
 */
export function useLearn() {
  const { actor } = useAuth();
  const addEntry = useLearnStore((s) => s.addEntry);

  const mutation = useMutation({
    mutationFn: async ({ concept, mode }: { concept: string; mode: LearnMode }): Promise<AnswerView> => {
      if (!actor) throw new Error("You need to be signed in to study.");
      const res = await askQuestion({
        query: concept,
        institution_id: actor.institutionId,
        mode,
      });
      return mapAskResponse(res, { id: randomId(), createdAt: new Date().toISOString() });
    },
    onSuccess: (answer) => {
      addEntry({ id: answer.id, concept: answer.query, answer, createdAt: answer.createdAt });
    },
  });

  return {
    explain: (concept: string, mode: LearnMode = "explain") => mutation.mutate({ concept, mode }),
    result: mutation.data,
    isPending: mutation.isPending,
    error: mutation.error,
    reset: mutation.reset,
  };
}
