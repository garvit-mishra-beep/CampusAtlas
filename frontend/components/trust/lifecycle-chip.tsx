import { Archive, History, PencilLine, ShieldCheck } from "lucide-react";
import type { LucideIcon } from "lucide-react";
import type { Lifecycle } from "@/lib/domain/types";
import { cn } from "@/lib/utils/cn";

/**
 * LifecycleChip — states whether content is in force *right now*, with colour AND
 * word AND icon (never colour alone). One of the product's core trust indicators:
 * a user always knows if what they're reading is Active / Superseded / Retired /
 * Draft (PRD §11, UX Guidelines §13).
 */
const CONFIG: Record<
  Lifecycle,
  { label: string; icon: LucideIcon; className: string }
> = {
  active: {
    label: "Active",
    icon: ShieldCheck,
    className: "bg-status-active-bg text-status-active",
  },
  superseded: {
    label: "Superseded",
    icon: History,
    className: "bg-status-superseded-bg text-status-superseded",
  },
  retired: {
    label: "Retired",
    icon: Archive,
    className: "bg-status-retired-bg text-status-retired",
  },
  draft: {
    label: "Draft",
    icon: PencilLine,
    className: "bg-status-draft-bg text-status-draft",
  },
};

export function LifecycleChip({
  status,
  className,
  showIcon = true,
}: {
  status: Lifecycle;
  className?: string;
  showIcon?: boolean;
}) {
  const { label, icon: Icon, className: tone } = CONFIG[status];
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded-[var(--radius-sm)] px-1.5 py-0.5 text-xs font-medium leading-none",
        tone,
        className,
      )}
    >
      {showIcon ? <Icon className="size-3" aria-hidden /> : null}
      {label}
    </span>
  );
}
