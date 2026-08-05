import { cva, type VariantProps } from "class-variance-authority";
import { AlertCircle, CheckCircle2, Info, TriangleAlert } from "lucide-react";
import { cn } from "@/lib/utils/cn";

/**
 * Alert — an inline, persistent message (not a transient toast). Semantic colour
 * always pairs with an icon and text so meaning never rests on colour alone.
 */
const alertVariants = cva("flex gap-3 rounded-[var(--radius-md)] border p-4 text-sm", {
  variants: {
    variant: {
      info: "border-info/30 bg-info-bg text-fg",
      success: "border-success/30 bg-success-bg text-fg",
      warning: "border-warning/30 bg-warning-bg text-fg",
      danger: "border-danger/30 bg-danger-bg text-fg",
    },
  },
  defaultVariants: { variant: "info" },
});

const icons = {
  info: Info,
  success: CheckCircle2,
  warning: TriangleAlert,
  danger: AlertCircle,
} as const;

export interface AlertProps
  extends React.HTMLAttributes<HTMLDivElement>,
    VariantProps<typeof alertVariants> {
  title?: string;
}

export function Alert({ className, variant = "info", title, children, ...props }: AlertProps) {
  const Icon = icons[variant ?? "info"];
  return (
    <div
      role="alert"
      className={cn(alertVariants({ variant }), className)}
      {...props}
    >
      <Icon
        className={cn(
          "mt-0.5 size-4 shrink-0",
          variant === "info" && "text-info",
          variant === "success" && "text-success",
          variant === "warning" && "text-warning",
          variant === "danger" && "text-danger",
        )}
        aria-hidden
      />
      <div className="flex flex-col gap-1">
        {title ? <p className="font-medium text-fg">{title}</p> : null}
        {children ? <div className="text-fg-muted">{children}</div> : null}
      </div>
    </div>
  );
}
