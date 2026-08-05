"use client";

import { forwardRef } from "react";
import { cn } from "@/lib/utils/cn";

/**
 * Input — a single-line text control. Height ≥44px on all sizes (touch target).
 * The `invalid` prop wires the error visual + `aria-invalid`; read-only differs
 * visibly from disabled. Colours come from tokens so both themes work.
 */
export interface InputProps extends React.InputHTMLAttributes<HTMLInputElement> {
  invalid?: boolean;
}

export const Input = forwardRef<HTMLInputElement, InputProps>(function Input(
  { className, invalid, "aria-invalid": ariaInvalid, ...props },
  ref,
) {
  return (
    <input
      ref={ref}
      aria-invalid={invalid || ariaInvalid || undefined}
      className={cn(
        "flex h-11 w-full rounded-[var(--radius-sm)] border bg-surface px-3 text-body text-fg",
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
