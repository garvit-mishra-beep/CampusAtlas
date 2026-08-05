"use client";

import { Languages } from "lucide-react";
import type { Language, ResponseMode } from "@/lib/api/types";
import { SegmentedControl, type SegmentOption } from "@/components/ui/segmented-control";
import {
  DropdownMenu,
  DropdownMenuCheckboxItem,
  DropdownMenuContent,
  DropdownMenuLabel,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { useFeature } from "@/lib/hooks/use-feature";

/**
 * ResponseControls — how the answer is produced: the response mode (a direct
 * answer, an explanation of the rule, or plain-language simplification) and the
 * language (English / Hindi / Hinglish). All three are real backend capabilities
 * (ResponseMode + Language). Controls are feature-flagged, so a tenant without,
 * say, translation simply doesn't see the language menu — never a dead control.
 */
const LANGUAGES: { value: Language; label: string }[] = [
  { value: "en", label: "English" },
  { value: "hi", label: "हिन्दी (Hindi)" },
  { value: "hinglish", label: "Hinglish" },
];

export function ResponseControls({
  mode,
  language,
  onModeChange,
  onLanguageChange,
}: {
  mode: ResponseMode;
  language: Language;
  onModeChange: (mode: ResponseMode) => void;
  onLanguageChange: (language: Language) => void;
}) {
  const explain = useFeature("explain-mode");
  const simplify = useFeature("simplify-mode");
  const translation = useFeature("translation");

  const modeOptions: SegmentOption<ResponseMode>[] = [
    { value: "answer", label: "Answer" },
    ...(explain ? [{ value: "explain" as const, label: "Explain" }] : []),
    ...(simplify ? [{ value: "simplify" as const, label: "Simplify" }] : []),
  ];

  const currentLang = LANGUAGES.find((l) => l.value === language) ?? LANGUAGES[0];

  return (
    <div className="flex flex-wrap items-center gap-2">
      {modeOptions.length > 1 ? (
        <SegmentedControl
          ariaLabel="Response mode"
          options={modeOptions}
          value={mode}
          onChange={onModeChange}
        />
      ) : null}

      {translation ? (
        <DropdownMenu>
          <DropdownMenuTrigger
            aria-label={`Language: ${currentLang.label}`}
            className="inline-flex h-9 items-center gap-1.5 rounded-[var(--radius-md)] border border-line bg-surface px-3 text-sm text-fg-muted transition-colors hover:text-fg focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
          >
            <Languages className="size-4" aria-hidden />
            {currentLang.label}
          </DropdownMenuTrigger>
          <DropdownMenuContent align="end">
            <DropdownMenuLabel>Answer language</DropdownMenuLabel>
            {LANGUAGES.map((l) => (
              <DropdownMenuCheckboxItem
                key={l.value}
                checked={l.value === language}
                onCheckedChange={() => onLanguageChange(l.value)}
              >
                {l.label}
              </DropdownMenuCheckboxItem>
            ))}
          </DropdownMenuContent>
        </DropdownMenu>
      ) : null}
    </div>
  );
}
