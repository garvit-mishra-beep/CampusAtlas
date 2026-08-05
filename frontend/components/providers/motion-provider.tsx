"use client";

import { MotionConfig } from "framer-motion";

/**
 * Motion provider. `reducedMotion="user"` makes every Framer animation honour the
 * OS "reduce motion" setting by default — meaning is never motion-dependent. The
 * shared transition here is the app's default rhythm (Ledger motion tokens): a
 * calm ease-out, ~220ms.
 */
export function MotionProvider({ children }: { children: React.ReactNode }) {
  return (
    <MotionConfig
      reducedMotion="user"
      transition={{ duration: 0.22, ease: [0.16, 1, 0.3, 1] }}
    >
      {children}
    </MotionConfig>
  );
}
