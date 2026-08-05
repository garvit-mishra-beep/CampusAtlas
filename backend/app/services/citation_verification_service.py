"""CitationVerificationService — performs strict citation quote and active-state verification (Tier 1)."""

from __future__ import annotations

import contextlib
import re
import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.context.types import ContextPackage
from app.models.document_version import DocumentVersion
from app.models.enums import LifecycleStatus


class CitationVerificationReport:
    def __init__(self, passed: bool, errors: list[str]) -> None:
        self.passed = passed
        self.errors = errors


class CitationVerificationService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def verify_citations(
        self, text: str, package: ContextPackage
    ) -> CitationVerificationReport:
        errors = []

        # 1. Parse markers [n]
        marker_pattern = re.compile(r"\[(\d+)\]")
        markers = [int(m) for m in marker_pattern.findall(text)]

        for m in markers:
            if m < 1 or m > len(package.blocks):
                errors.append(f"Citation index [{m}] is out of range.")
                continue

            block = package.blocks[m - 1]

            # Verify active document version
            for citation in block.citations:
                version_uuid: Any = citation.document_version_id
                if isinstance(version_uuid, str):
                    with contextlib.suppress(ValueError):
                        version_uuid = uuid.UUID(version_uuid)
                stmt = select(DocumentVersion).where(DocumentVersion.id == version_uuid)
                res = await self._session.execute(stmt)
                version = res.scalars().first()
                if not version or version.lifecycle_status != LifecycleStatus.ACTIVE:
                    errors.append(
                        f"Citation [{m}] references an inactive or deleted document version: {citation.document_version_id}."
                    )

        # 2. Quote matching verification
        # Extract quoted text (at least 5 characters) followed by citation marker
        quote_pattern = re.compile(r'"([^"\n]{5,})"\s*\[(\d+)\]')
        for match in quote_pattern.finditer(text):
            quoted_text = match.group(1).strip()
            block_idx = int(match.group(2))

            if 1 <= block_idx <= len(package.blocks):
                block = package.blocks[block_idx - 1]
                norm_quote = self._normalize(quoted_text)
                norm_block = self._normalize(block.text)

                if norm_quote not in norm_block:
                    errors.append(
                        f"Quoted text '{quoted_text}' not found in cited block [{block_idx}]."
                    )

        return CitationVerificationReport(passed=len(errors) == 0, errors=errors)

    def _normalize(self, val: str) -> str:
        return re.sub(r"\W+", "", val.lower())
