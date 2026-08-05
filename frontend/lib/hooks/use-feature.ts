"use client";

import { DEFAULT_FLAGS, type FeatureFlag } from "@/lib/config/features";

/**
 * Read a feature flag. Today flags come from build-time defaults; when a
 * per-tenant flags endpoint is consumed, this hook swaps its source with no
 * call-site changes. The client renders honestly on flags but never trusts them
 * as a security boundary (the server re-checks).
 */
export function useFeature(flag: FeatureFlag): boolean {
  return DEFAULT_FLAGS[flag];
}
