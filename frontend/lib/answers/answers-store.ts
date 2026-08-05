import { create } from "zustand";
import { createJSONStorage, persist } from "zustand/middleware";
import type { AnswerView } from "@/lib/domain/types";
import { safeStorage } from "@/lib/utils/safe-storage";

/**
 * The durable client-side answer store. Because the backend has no conversation
 * store (reconciliation decision), each ask produces an Answer document persisted
 * here so it survives reload, is re-openable from History, and is readable offline.
 * Bookmarks are a flag on the same store.
 */
interface AnswersState {
  byId: Record<string, AnswerView>;
  order: string[]; // most-recent first
  bookmarks: Record<string, true>;

  addAnswer: (answer: AnswerView) => void;
  getAnswer: (id: string) => AnswerView | undefined;
  removeAnswer: (id: string) => void;
  toggleBookmark: (id: string) => void;
  clearHistory: () => void;
}

const MAX_ANSWERS = 200;

export const useAnswersStore = create<AnswersState>()(
  persist(
    (set, get) => ({
      byId: {},
      order: [],
      bookmarks: {},

      addAnswer: (answer) =>
        set((s) => {
          const order = [answer.id, ...s.order.filter((id) => id !== answer.id)];
          const trimmed = order.slice(0, MAX_ANSWERS);
          const dropped = order.slice(MAX_ANSWERS);
          const byId = { ...s.byId, [answer.id]: answer };
          for (const id of dropped) {
            if (!s.bookmarks[id]) delete byId[id]; // keep bookmarked answers
          }
          return { byId, order: trimmed };
        }),

      getAnswer: (id) => get().byId[id],

      removeAnswer: (id) =>
        set((s) => {
          const byId = { ...s.byId };
          delete byId[id];
          const bookmarks = { ...s.bookmarks };
          delete bookmarks[id];
          return { byId, bookmarks, order: s.order.filter((x) => x !== id) };
        }),

      toggleBookmark: (id) =>
        set((s) => {
          const bookmarks = { ...s.bookmarks };
          if (bookmarks[id]) delete bookmarks[id];
          else bookmarks[id] = true;
          return { bookmarks };
        }),

      clearHistory: () => set({ byId: {}, order: [], bookmarks: {} }),
    }),
    { name: "campusatlas.answers.v1", storage: createJSONStorage(safeStorage) },
  ),
);
