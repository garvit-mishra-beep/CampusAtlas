"use client";

import * as LabelPrimitive from "@radix-ui/react-label";
import { cn } from "@/lib/utils/cn";

/**
 * Label — always visible, associated with its control (never placeholder-only).
 * A required field is marked with an asterisk that is also announced to SR users.
 */
export function Label({
  className,
  required,
  children,
  ...props
}: React.ComponentProps<typeof LabelPrimitive.Root> & { required?: boolean }) {
  return (
    <LabelPrimitive.Root
      className={cn("block text-sm font-medium text-fg", className)}
      {...props}
    >
      {children}
      {required ? (
        <span className="ml-0.5 text-danger" aria-hidden>
          *
        </span>
      ) : null}
      {required ? <span className="sr-only"> (required)</span> : null}
    </LabelPrimitive.Root>
  );
}
