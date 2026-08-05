"use client";

import { useId } from "react";
import { AlertCircle } from "lucide-react";
import { Label } from "@/components/ui/label";
import { cn } from "@/lib/utils/cn";

/**
 * Field — binds label + control + helper + error with correct aria wiring so no
 * engineer can forget accessibility. Pass a render function that receives the
 * generated ids; the control it returns is described-by the helper/error and
 * flagged invalid when an error is present. Errors use role="alert".
 */
export interface FieldProps {
  label: string;
  required?: boolean;
  helper?: string;
  error?: string;
  className?: string;
  children: (ids: { id: string; describedBy: string | undefined; invalid: boolean }) => React.ReactNode;
}

export function Field({ label, required, helper, error, className, children }: FieldProps) {
  const id = useId();
  const helperId = `${id}-helper`;
  const errorId = `${id}-error`;
  const describedBy = [helper ? helperId : null, error ? errorId : null].filter(Boolean).join(" ") || undefined;

  return (
    <div className={cn("flex flex-col gap-1.5", className)}>
      <Label htmlFor={id} required={required}>
        {label}
      </Label>
      {children({ id, describedBy, invalid: Boolean(error) })}
      {helper && !error ? (
        <p id={helperId} className="text-xs text-fg-subtle">
          {helper}
        </p>
      ) : null}
      {error ? (
        <p id={errorId} role="alert" className="flex items-center gap-1 text-xs text-danger">
          <AlertCircle className="size-3.5 shrink-0" aria-hidden />
          {error}
        </p>
      ) : null}
    </div>
  );
}
