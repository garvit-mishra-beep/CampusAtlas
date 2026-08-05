import { create } from "zustand";
import { createJSONStorage, persist } from "zustand/middleware";
import type { AnswerView } from "@/lib/domain/types";
import { safeStorage } from "@/lib/utils/safe-storage";

/**
 * Studied concepts — the durable record of what a learner has explored in Atlas
 * Learn. Kept separate from Ask history because studying is a distinct activity;
 * each entry is a grounded, cited explanation (an AnswerView produced in explain or
 * simplify mode). Persisted client-side, like the rest of the learner's data.
 */
export interface LearnEntry {
  id: string;
  concept: string;
  answer: AnswerView;
  createdAt: string;
}

interface LearnState {
  byId: Record<string, LearnEntry>;
  order: string[]; // most-recent first
  addEntry: (entry: LearnEntry) => void;
  getEntry: (id: string) => LearnEntry | undefined;
  removeEntry: (id: string) => void;
  clear: () => void;
}

const MAX_ENTRIES = 200;

export const useLearnStore = create<LearnState>()(
  persist(
    (set, get) => ({
      byId: {},
      order: [],
      addEntry: (entry) =>
        set((s) => {
          const order = [entry.id, ...s.order.filter((id) => id !== entry.id)].slice(0, MAX_ENTRIES);
          const byId = { ...s.byId, [entry.id]: entry };
          for (const id of Object.keys(byId)) {
            if (!order.includes(id)) delete byId[id];
          }
          return { byId, order };
        }),
      getEntry: (id) => get().byId[id],
      removeEntry: (id) =>
        set((s) => {
          const byId = { ...s.byId };
          delete byId[id];
          return { byId, order: s.order.filter((x) => x !== id) };
        }),
      clear: () => set({ byId: {}, order: [] }),
    }),
    { name: "campusatlas.learn.v1", storage: createJSONStorage(safeStorage) },
  ),
);
