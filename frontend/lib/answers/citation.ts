import type { AnswerView } from "@/lib/domain/types";
import { formatDate } from "@/lib/utils/format";

/**
 * Format an answer as a portable citation so trust survives the export (UX
 * Guidelines §14): the answer text plus each cited source's title, section, pages,
 * and version, and the date the answer was produced. Everything the reader needs to
 * verify it outside CampusAtlas travels with the text.
 */
export function formatCitation(answer: AnswerView): string {
  const lines: string[] = [];
  lines.push(answer.query.trim());
  lines.push("");
  lines.push(answer.answerText.trim());
  if (answer.sources.length > 0) {
    lines.push("");
    lines.push("Sources:");
    answer.sources.forEach((s, i) => {
      const parts = [s.documentTitle];
      if (s.versionNumber != null) parts.push(`v${s.versionNumber}`);
      if (s.sectionHeading) parts.push(s.sectionHeading);
      if (s.pageStart != null) {
        parts.push(
          s.pageEnd && s.pageEnd !== s.pageStart ? `pp.${s.pageStart}–${s.pageEnd}` : `p.${s.pageStart}`,
        );
      }
      lines.push(`[${i + 1}] ${parts.join(", ")}`);
    });
  }
  lines.push("");
  lines.push(`Retrieved from CampusAtlas on ${formatDate(answer.createdAt)}.`);
  return lines.join("\n");
}
