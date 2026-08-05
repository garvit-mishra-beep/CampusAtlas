"use client";

import { useMutation } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { askQuestion } from "@/lib/api/chat";
import type { AskRequest, Language, ResponseMode } from "@/lib/api/types";
import { mapAskResponse } from "@/lib/domain/map";
import { useAnswersStore } from "@/lib/answers/answers-store";
import { useAuth } from "@/lib/auth/auth-provider";
import { randomId } from "@/lib/utils/id";

/**
 * useAsk — the core loop. Sends the question (scoped to the actor's institution),
 * assembles a durable Answer, persists it, and navigates to its permalink. The ask
 * is a mutation (loading/error states) whose *result* becomes an addressable
 * resource, not an ephemeral chat turn.
 */
export function useAsk() {
  const router = useRouter();
  const { actor } = useAuth();
  const addAnswer = useAnswersStore((s) => s.addAnswer);

  const mutation = useMutation({
    mutationFn: async (input: { query: string; language?: Language; mode?: ResponseMode }) => {
      if (!actor) throw new Error("You need to be signed in to ask.");
      const body: AskRequest = {
        query: input.query,
        institution_id: actor.institutionId,
        language: input.language,
        mode: input.mode,
      };
      const res = await askQuestion(body);
      return mapAskResponse(res, { id: randomId(), createdAt: new Date().toISOString() });
    },
    onSuccess: (answer) => {
      addAnswer(answer);
      router.push(`/answers/${answer.id}`);
    },
  });

  return {
    ask: mutation.mutate,
    isAsking: mutation.isPending,
    error: mutation.error,
    reset: mutation.reset,
  };
}
