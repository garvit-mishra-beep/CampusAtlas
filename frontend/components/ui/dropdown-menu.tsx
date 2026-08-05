"use client";

import * as Menu from "@radix-ui/react-dropdown-menu";
import { Check } from "lucide-react";
import { cn } from "@/lib/utils/cn";

/**
 * DropdownMenu — action menus and context menus. Full keyboard nav (arrows,
 * type-ahead, Escape), permission-filtered items supplied by the caller,
 * destructive items grouped last via the `danger` item variant.
 */
export const DropdownMenu = Menu.Root;
export const DropdownMenuTrigger = Menu.Trigger;
export const DropdownMenuGroup = Menu.Group;

export function DropdownMenuContent({
  className,
  align = "start",
  sideOffset = 6,
  ...props
}: React.ComponentProps<typeof Menu.Content>) {
  return (
    <Menu.Portal>
      <Menu.Content
        align={align}
        sideOffset={sideOffset}
        className={cn(
          "ca-dialog z-[50] min-w-48 rounded-[var(--radius-md)] border border-line bg-surface p-1 shadow-lg focus:outline-none",
          className,
        )}
        {...props}
      />
    </Menu.Portal>
  );
}

export function DropdownMenuItem({
  className,
  danger,
  inset,
  ...props
}: React.ComponentProps<typeof Menu.Item> & { danger?: boolean; inset?: boolean }) {
  return (
    <Menu.Item
      className={cn(
        "flex h-9 cursor-pointer select-none items-center gap-2 rounded-[var(--radius-sm)] px-2 text-sm outline-none",
        "focus:bg-surface-hover data-[disabled]:pointer-events-none data-[disabled]:opacity-50",
        inset && "pl-8",
        danger ? "text-danger focus:bg-danger-bg" : "text-fg",
        className,
      )}
      {...props}
    />
  );
}

export function DropdownMenuCheckboxItem({
  className,
  children,
  ...props
}: React.ComponentProps<typeof Menu.CheckboxItem>) {
  return (
    <Menu.CheckboxItem
      className={cn(
        "relative flex h-9 cursor-pointer select-none items-center gap-2 rounded-[var(--radius-sm)] pl-8 pr-2 text-sm text-fg outline-none focus:bg-surface-hover",
        className,
      )}
      {...props}
    >
      <Menu.ItemIndicator className="absolute left-2 inline-flex">
        <Check className="size-4" aria-hidden />
      </Menu.ItemIndicator>
      {children}
    </Menu.CheckboxItem>
  );
}

export function DropdownMenuLabel({ className, ...props }: React.ComponentProps<typeof Menu.Label>) {
  return (
    <Menu.Label
      className={cn("px-2 py-1.5 text-xs font-medium uppercase tracking-wide text-fg-subtle", className)}
      {...props}
    />
  );
}

export function DropdownMenuSeparator({ className, ...props }: React.ComponentProps<typeof Menu.Separator>) {
  return <Menu.Separator className={cn("my-1 h-px bg-line", className)} {...props} />;
}
