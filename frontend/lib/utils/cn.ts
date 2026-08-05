import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

/**
 * Merge Tailwind class names deterministically: `clsx` resolves conditionals,
 * `twMerge` resolves conflicting utilities (last wins). Every component uses this
 * so callers can safely override styles via `className`.
 */
export function cn(...inputs: ClassValue[]): string {
  return twMerge(clsx(inputs));
}
