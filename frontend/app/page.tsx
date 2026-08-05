"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";

/**
 * Root — routes into the reading surface. The (atlas) layout's guard sends
 * unauthenticated users on to sign-in, so "/" simply forwards to Ask.
 */
export default function Home() {
  const router = useRouter();
  useEffect(() => {
    router.replace("/ask");
  }, [router]);

  return (
    <div className="flex min-h-dvh items-center justify-center text-sm text-fg-subtle">
      Opening CampusAtlas…
    </div>
  );
}
