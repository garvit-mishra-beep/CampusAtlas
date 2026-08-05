import { create } from "zustand";

/**
 * Ephemeral UI state that several components coordinate on — command bar open,
 * the mobile Evidence sheet, the active drawer. Server state never lives here
 * (that is TanStack Query's job); this is purely view state.
 */
interface UiState {
  commandBarOpen: boolean;
  evidenceSheetOpen: boolean;
  activeDrawer: string | null;

  openCommandBar: () => void;
  closeCommandBar: () => void;
  toggleCommandBar: () => void;
  setEvidenceSheet: (open: boolean) => void;
  openDrawer: (id: string) => void;
  closeDrawer: () => void;
}

export const useUiStore = create<UiState>((set) => ({
  commandBarOpen: false,
  evidenceSheetOpen: false,
  activeDrawer: null,

  openCommandBar: () => set({ commandBarOpen: true }),
  closeCommandBar: () => set({ commandBarOpen: false }),
  toggleCommandBar: () => set((s) => ({ commandBarOpen: !s.commandBarOpen })),
  setEvidenceSheet: (open) => set({ evidenceSheetOpen: open }),
  openDrawer: (id) => set({ activeDrawer: id }),
  closeDrawer: () => set({ activeDrawer: null }),
}));
