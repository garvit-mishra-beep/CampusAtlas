"use client";

import { forwardRef } from "react";
import { cn } from "@/lib/utils/cn";

/**
 * Textarea — multi-line text control (e.g. feedback comment). Same token-driven
 * styling and error/read-only semantics as Input.
 */
export interface TextareaProps extends React.TextareaHTMLAttributes<HTMLTextAreaElement> {
  invalid?: boolean;
}

export const Textarea = forwardRef<HTMLTextAreaElement, TextareaProps>(function Textarea(
  { className, invalid, "aria-invalid": ariaInvalid, ...props },
  ref,
) {
  return (
    <textarea
      ref={ref}
      aria-invalid={invalid || ariaInvalid || undefined}
      className={cn(
        "flex min-h-24 w-full rounded-[var(--radius-sm)] border bg-surface px-3 py-2 text-body text-fg",
        "placeholder:text-fg-subtle transition-colors",
        "focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring",
        "disabled:cursor-not-allowed disabled:opacity-50",
        "read-only:bg-surface-sunken read-only:text-fg-muted",
        invalid ? "border-danger" : "border-line-strong",
        className,
      )}
      {...props}
    />
  );
});
