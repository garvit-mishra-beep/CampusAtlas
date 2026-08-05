"use client";

import { useState } from "react";
import { Check, Copy } from "lucide-react";
import { toast } from "sonner";
import type { AnswerView } from "@/lib/domain/types";
import { formatCitation } from "@/lib/answers/citation";
import { Button } from "@/components/ui/button";

/**
 * CopyCitationButton — copies the answer plus its full source provenance and date,
 * so the trust furniture travels with the text. Confirms *what* was copied (not a
 * bare "copied!") and offers a selectable fallback if the clipboard is blocked.
 */
export function CopyCitationButton({ answer }: { answer: AnswerView }) {
  const [copied, setCopied] = useState(false);

  const onCopy = async () => {
    const text = formatCitation(answer);
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
      toast.success("Answer, sources, and date copied", {
        description: "You can paste this anywhere and it stays verifiable.",
      });
    } catch {
      toast.error("Couldn't access the clipboard", {
        description: "Select and copy the answer manually.",
      });
    }
  };

  return (
    <Button variant="secondary" size="sm" onClick={onCopy}>
      {copied ? <Check className="size-4" aria-hidden /> : <Copy className="size-4" aria-hidden />}
      Copy as citation
    </Button>
  );
}
