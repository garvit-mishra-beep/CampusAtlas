"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import * as Dialog from "@radix-ui/react-dialog";
import { useRouter } from "next/navigation";
import { ArrowRight, CornerDownLeft, Search } from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { NAV_ITEMS } from "@/components/shell/nav-items";
import { useUiStore } from "@/lib/stores/ui-store";
import { useAnswersStore } from "@/lib/answers/answers-store";
import { useAsk } from "@/lib/answers/use-ask";
import { useHotkey } from "@/lib/hooks/use-hotkey";
import { useFeature } from "@/lib/hooks/use-feature";
import { Kbd } from "@/components/ui/kbd";
import { cn } from "@/lib/utils/cn";

/**
 * CommandBar (⌘K) — the reading surface's spine: one gesture to ask, navigate, or
 * re-open a recent answer. It detects intent from the input (a real question →
 * "Ask"; otherwise filter nav + recents) and never fires anything destructive.
 * Combobox semantics (aria-activedescendant) make it fully keyboard-driven.
 */
interface Item {
  id: string;
  label: string;
  hint?: string;
  icon: LucideIcon;
  run: () => void;
}

export function CommandBar() {
  const enabled = useFeature("command-bar");
  const open = useUiStore((s) => s.commandBarOpen);
  const openBar = useUiStore((s) => s.openCommandBar);
  const closeBar = useUiStore((s) => s.closeCommandBar);
  const router = useRouter();
  const { ask } = useAsk();
  const byId = useAnswersStore((s) => s.byId);
  const order = useAnswersStore((s) => s.order);

  const [query, setQuery] = useState("");
  const [active, setActive] = useState(0);
  const listId = "command-bar-list";
  const inputRef = useRef<HTMLInputElement>(null);

  useHotkey("mod+k", (e) => {
    e.preventDefault();
    openBar();
  });

  // Reset transient state whenever the palette opens.
  useEffect(() => {
    if (open) {
      setQuery("");
      setActive(0);
    }
  }, [open]);

  const items = useMemo<Item[]>(() => {
    const q = query.trim();
    const list: Item[] = [];

    if (q.length > 0) {
      list.push({
        id: "ask",
        label: `Ask “${q}”`,
        hint: "Enter",
        icon: Search,
        run: () => {
          ask({ query: q });
          closeBar();
        },
      });
    }

    const nav = NAV_ITEMS.filter((n) => !q || n.label.toLowerCase().includes(q.toLowerCase()));
    for (const n of nav) {
      list.push({
        id: `nav-${n.href}`,
        label: `Go to ${n.label}`,
        icon: n.icon,
        run: () => {
          router.push(n.href);
          closeBar();
        },
      });
    }

    const recents = order
      .map((id) => byId[id])
      .filter(Boolean)
      .filter((a) => !q || a.query.toLowerCase().includes(q.toLowerCase()))
      .slice(0, 5);
    for (const a of recents) {
      list.push({
        id: `answer-${a.id}`,
        label: a.query,
        hint: "Answer",
        icon: ArrowRight,
        run: () => {
          router.push(`/answers/${a.id}`);
          closeBar();
        },
      });
    }

    return list;
  }, [query, order, byId, ask, router, closeBar]);

  useEffect(() => {
    setActive((i) => Math.min(i, Math.max(0, items.length - 1)));
  }, [items.length]);

  if (!enabled) return null;

  const onKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setActive((i) => (i + 1) % Math.max(1, items.length));
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setActive((i) => (i - 1 + items.length) % Math.max(1, items.length));
    } else if (e.key === "Enter") {
      e.preventDefault();
      items[active]?.run();
    }
  };

  return (
    <Dialog.Root open={open} onOpenChange={(o) => (o ? openBar() : closeBar())}>
      <Dialog.Portal>
        <Dialog.Overlay className="ca-overlay fixed inset-0 z-[80] bg-[var(--color-scrim)]" />
        <Dialog.Content
          className="ca-dialog fixed left-1/2 top-[14vh] z-[80] w-[calc(100vw-2rem)] max-w-[640px] -translate-x-1/2 overflow-hidden rounded-[var(--radius-xl)] border border-line bg-surface shadow-2xl focus:outline-none"
          aria-label="Command palette"
        >
          <Dialog.Title className="sr-only">Command palette</Dialog.Title>
          <div className="flex items-center gap-2 border-b border-line px-4">
            <Search className="size-4 shrink-0 text-fg-subtle" aria-hidden />
            <input
              ref={inputRef}
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              onKeyDown={onKeyDown}
              role="combobox"
              aria-expanded
              aria-controls={listId}
              aria-activedescendant={items[active] ? `cmd-${items[active].id}` : undefined}
              placeholder="Ask a question, or jump to…"
              className="h-12 flex-1 bg-transparent text-body text-fg placeholder:text-fg-subtle focus:outline-none"
            />
          </div>

          <ul id={listId} role="listbox" className="max-h-80 overflow-y-auto p-2">
            {items.length === 0 ? (
              <li className="px-3 py-6 text-center text-sm text-fg-subtle">
                Type a question to ask, or a page to jump to.
              </li>
            ) : (
              items.map((item, i) => {
                const Icon = item.icon;
                const selected = i === active;
                return (
                  <li
                    key={item.id}
                    id={`cmd-${item.id}`}
                    role="option"
                    aria-selected={selected}
                    onMouseEnter={() => setActive(i)}
                    onClick={() => item.run()}
                    className={cn(
                      "flex cursor-pointer items-center gap-3 rounded-[var(--radius-md)] px-3 py-2.5 text-sm",
                      selected ? "bg-surface-hover text-fg" : "text-fg-muted",
                    )}
                  >
                    <Icon className="size-4 shrink-0 text-fg-subtle" aria-hidden />
                    <span className="min-w-0 flex-1 truncate">{item.label}</span>
                    {item.hint ? <span className="text-xs text-fg-subtle">{item.hint}</span> : null}
                  </li>
                );
              })
            )}
          </ul>

          <div className="flex items-center gap-3 border-t border-line px-4 py-2 text-xs text-fg-subtle">
            <span className="inline-flex items-center gap-1">
              <Kbd>↑</Kbd>
              <Kbd>↓</Kbd> to navigate
            </span>
            <span className="inline-flex items-center gap-1">
              <Kbd>
                <CornerDownLeft className="size-3" aria-hidden />
              </Kbd>{" "}
              to select
            </span>
            <span className="inline-flex items-center gap-1">
              <Kbd>esc</Kbd> to close
            </span>
          </div>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
