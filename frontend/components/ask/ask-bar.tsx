"use client";

import { useState } from "react";
import { ArrowUp } from "lucide-react";
import { Spinner } from "@/components/ui/spinner";
import { useOnlineStatus } from "@/lib/hooks/use-online-status";
import { cn } from "@/lib/utils/cn";

/**
 * AskBar — a query bar, not a chat composer. Plain-language in, no syntax required.
 * Submits on Enter (Shift+Enter for a newline). Disabled offline with an honest
 * message (a possibly-stale institutional answer served silently is worse than
 * "not now"). The submit control is a real button with a busy state.
 */
export function AskBar({
  onSubmit,
  busy,
  autoFocus,
  placeholder = "Ask about a policy, rule, or requirement…",
  className,
}: {
  onSubmit: (query: string) => void;
  busy?: boolean;
  autoFocus?: boolean;
  placeholder?: string;
  className?: string;
}) {
  const [value, setValue] = useState("");
  const online = useOnlineStatus();
  const canSubmit = value.trim().length > 0 && !busy && online;

  const submit = () => {
    if (!canSubmit) return;
    onSubmit(value.trim());
    setValue("");
  };

  return (
    <div className={cn("flex flex-col gap-1.5", className)}>
      <div className="flex items-end gap-2 rounded-[var(--radius-lg)] border border-line-strong bg-surface p-2 focus-within:border-accent focus-within:ring-1 focus-within:ring-accent">
        <label htmlFor="ask" className="sr-only">
          Your question
        </label>
        <textarea
          id="ask"
          value={value}
          autoFocus={autoFocus}
          onChange={(e) => setValue(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              submit();
            }
          }}
          rows={1}
          placeholder={placeholder}
          className="max-h-40 min-h-11 flex-1 resize-none bg-transparent px-2 py-2.5 text-body text-fg placeholder:text-fg-subtle focus:outline-none"
        />
        <button
          type="button"
          onClick={submit}
          disabled={!canSubmit}
          aria-label="Ask"
          className="inline-flex size-9 shrink-0 items-center justify-center rounded-[var(--radius-md)] bg-accent text-fg-on-accent transition-colors hover:bg-accent-hover disabled:opacity-40 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
        >
          {busy ? <Spinner className="size-4" /> : <ArrowUp className="size-4" aria-hidden />}
        </button>
      </div>
      {!online ? (
        <p className="px-1 text-xs text-warning">
          You&apos;re offline. You can read answers you&apos;ve already opened, but new questions need a
          connection.
        </p>
      ) : null}
    </div>
  );
}
