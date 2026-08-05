import { create } from "zustand";

/**
 * The claim↔source binding bus — the coordination behind the signature Evidence
 * Rail interaction (hover a claim → its source lights up, and vice versa). Kept
 * out of props so the AnswerCanvas and EvidenceRail (potentially far apart in the
 * tree) stay in sync without prop-drilling. Feature components in Phase 15 read
 * and drive this.
 */
interface BindingState {
  /** The claim the user is focusing (hover/keyboard), or null. */
  focusedClaimId: string | null;
  /** The source the user is focusing, or null. */
  focusedSourceId: string | null;

  focusClaim: (claimId: string | null) => void;
  focusSource: (sourceId: string | null) => void;
  clear: () => void;
}

export const useBindingStore = create<BindingState>((set) => ({
  focusedClaimId: null,
  focusedSourceId: null,
  focusClaim: (claimId) => set({ focusedClaimId: claimId }),
  focusSource: (sourceId) => set({ focusedSourceId: sourceId }),
  clear: () => set({ focusedClaimId: null, focusedSourceId: null }),
}));
