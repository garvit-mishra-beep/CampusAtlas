from __future__ import annotations

from dataclasses import dataclass
import re

@dataclass
class ExtractedEntities:
    department: str | None = None
    policy: str | None = None
    temporal: str | None = None
    version: str | None = None
    exception: bool = False

class EntityExtractorService:
    def extract(self, query: str) -> ExtractedEntities:
        q_lower = query.lower()
        
        # 1. Department
        department = None
        depts = ["registrar", "finance", "bursar", "admissions", "academic affairs", "housing", "library", "it", "human resources"]
        for dept in depts:
            if dept == "it":
                if re.search(r"\bit\b", q_lower):
                    department = "IT"
                    break
            elif dept in q_lower:
                department = dept.title()
                break
                
        # 2. Policy
        policy = None
        policies = ["attendance", "grading", "refund", "admission", "housing", "it policy", "code of conduct", "parking"]
        for pol in policies:
            if pol in q_lower:
                policy = pol.title()
                break

        # 3. Temporal
        temporal = None
        year_match = re.search(r"\b(20\d{2})\b", query)
        if year_match:
            year = year_match.group(1)
            if "before" in q_lower:
                temporal = f"before {year}"
            elif "after" in q_lower or "since" in q_lower:
                temporal = f"after {year}"
            else:
                temporal = year
        elif "timeline" in q_lower or "effective" in q_lower or "superseded" in q_lower:
            temporal = "temporal_general"

        # 4. Version
        version = None
        version_match = re.search(r"\bv(\d+)\b", q_lower)
        if version_match:
            version = f"v{version_match.group(1)}"
        elif "version" in q_lower:
            num_match = re.search(r"version\s*(\d+)", q_lower)
            if num_match:
                version = f"v{num_match.group(1)}"

        # 5. Exception
        exception = any(term in q_lower for term in ["exception", "unless", "excluding", "except for", "waiver", "special permission"])

        return ExtractedEntities(
            department=department,
            policy=policy,
            temporal=temporal,
            version=version,
            exception=exception
        )
