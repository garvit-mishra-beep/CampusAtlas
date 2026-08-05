"""ContextCompressionService — removes semantic sentence-level redundancies across context blocks (Tier 2)."""

from __future__ import annotations

import re

from app.context.types import ContextPackage


class ContextCompressionService:
    def compress(self, package: ContextPackage) -> ContextPackage:
        seen_sentences: set[str] = set()

        for block in package.blocks:
            # Split sentences using standard punctuation boundaries
            sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", block.text) if s.strip()]
            unique_sentences = []

            for s in sentences:
                norm = re.sub(r"\W+", "", s.lower())
                if not norm:
                    continue
                if norm not in seen_sentences:
                    seen_sentences.add(norm)
                    unique_sentences.append(s)

            if unique_sentences:
                block.rendered_text = " ".join(unique_sentences)
            else:
                # Keep the first sentence as a fallback to avoid empty blocks
                block.rendered_text = sentences[0] if sentences else ""

        return package
