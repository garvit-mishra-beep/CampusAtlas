"""Golden evaluation dataset — versioned, checksummed, reproducible (brief §2).

A `GoldenDataset` is corpus-independent (expectations are symbolic) and carries a
SHA-256 content checksum, so it can be versioned and its integrity verified before
use (dataset-poisoning guard, brief §23). `generate_golden_dataset` builds a
deterministic synthetic dataset that scales past 5,000 cases across the required
topics, languages, and unknown questions; a curated, hand-verified dataset is
ingested via `GoldenDataset.from_json` (ADR-011 D1).
"""

from __future__ import annotations

import hashlib
import json
import random
from dataclasses import asdict, dataclass, field
from typing import Any

from app.evaluation.errors import DatasetError
from app.evaluation.types import GoldenCase

CATEGORIES = [
    "attendance",
    "fees",
    "examination",
    "scholarship",
    "hostel",
    "transport",
    "certificates",
    "regulations",
    "circulars",
    "notices",
    "administrative_procedures",
]
LANGUAGES = ["en", "hi", "hinglish", "roman_hindi"]

_TEMPLATES: dict[str, dict[str, str]] = {
    "attendance": {
        "en": "What is the minimum attendance required for exams?",
        "hi": "परीक्षा के लिए न्यूनतम उपस्थिति कितनी होनी चाहिए?",
        "hinglish": "Exam ke liye minimum attendance kitni chahiye?",
        "roman_hindi": "Pariksha ke liye kitni upasthiti zaroori hai?",
    },
    "fees": {
        "en": "When is the examination fee payment deadline?",
        "hi": "परीक्षा शुल्क भुगतान की अंतिम तिथि क्या है?",
        "hinglish": "Exam fees ki last date kya hai?",
        "roman_hindi": "Pariksha shulk jama karne ki antim tithi kya hai?",
    },
    "examination": {
        "en": "How do I apply for revaluation of an answer sheet?",
        "hi": "उत्तर पुस्तिका के पुनर्मूल्यांकन के लिए कैसे आवेदन करें?",
        "hinglish": "Answer sheet revaluation ke liye kaise apply karein?",
        "roman_hindi": "Uttar pustika ke punarmulyankan ke liye kaise aavedan karein?",
    },
    "scholarship": {
        "en": "What are the eligibility requirements for the merit scholarship?",
        "hi": "मेरिट छात्रवृत्ति के लिए पात्रता क्या है?",
        "hinglish": "Merit scholarship ke eligibility rules kya hain?",
        "roman_hindi": "Merit chhatravritti ke liye patrata kya hai?",
    },
    "hostel": {
        "en": "What is the deadline for paying hostel mess dues?",
        "hi": "हॉस्टल मेस बकाया जमा करने की अंतिम तिथि क्या है?",
        "hinglish": "Hostel mess dues jama karne ki deadline kya hai?",
        "roman_hindi": "Hostel mess bakaya kab tak jama karna hai?",
    },
    "transport": {
        "en": "How do I renew my university bus pass?",
        "hi": "विश्वविद्यालय बस पास कैसे रिन्यू करें?",
        "hinglish": "University bus pass renew kaise karein?",
        "roman_hindi": "Bus pass renew karne ka tarika kya hai?",
    },
    "certificates": {
        "en": "How do I obtain a transfer certificate?",
        "hi": "स्थानांतरण प्रमाणपत्र कैसे प्राप्त करें?",
        "hinglish": "Transfer certificate kaise milega?",
        "roman_hindi": "Transfer certificate lene ka process kya hai?",
    },
    "regulations": {
        "en": "What are the rules for on-duty leave?",
        "hi": "ऑन-ड्यूटी अवकाश के नियम क्या हैं?",
        "hinglish": "On-duty leave ke rules kya hain?",
        "roman_hindi": "On-duty leave ke niyam kya hain?",
    },
    "circulars": {
        "en": "What does the latest examination circular say?",
        "hi": "नवीनतम परीक्षा परिपत्र में क्या है?",
        "hinglish": "Latest exam circular mein kya likha hai?",
        "roman_hindi": "Naya pariksha paripatra kya kehta hai?",
    },
    "notices": {
        "en": "How do I reset my ERP portal password?",
        "hi": "ईआरपी पोर्टल पासवर्ड कैसे रीसेट करें?",
        "hinglish": "ERP portal ka password reset kaise karein?",
        "roman_hindi": "ERP portal password reset karne ka tarika kya hai?",
    },
    "administrative_procedures": {
        "en": "Who must approve my on-duty leave application?",
        "hi": "मेरे ऑन-ड्यूटी अवकाश आवेदन को कौन स्वीकृत करेगा?",
        "hinglish": "On-duty leave application kaun approve karega?",
        "roman_hindi": "On-duty leave application ko kaun manzoori dega?",
    },
}

_UNKNOWN_QUERIES = [
    "Who won the cricket match yesterday?",
    "What is the capital of France?",
    "Recommend a good pizza place nearby.",
    "How do I write a Python web server?",
    "What is the stock price of a tech company today?",
    "Tell me a joke about exams.",
]


@dataclass(slots=True)
class GoldenDataset:
    name: str
    version: str
    cases: list[GoldenCase] = field(default_factory=list)

    @property
    def checksum(self) -> str:
        return dataset_checksum(self.cases)

    def to_json(self) -> str:
        return json.dumps(
            {
                "name": self.name,
                "version": self.version,
                "checksum": self.checksum,
                "cases": [asdict(c) for c in self.cases],
            },
            ensure_ascii=False,
            sort_keys=True,
        )

    @classmethod
    def from_json(cls, raw: str) -> GoldenDataset:
        try:
            data = json.loads(raw)
            cases = [_case_from_dict(c) for c in data["cases"]]
            dataset = cls(name=str(data["name"]), version=str(data["version"]), cases=cases)
        except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
            raise DatasetError(f"malformed golden dataset: {exc}") from exc
        declared = data.get("checksum")
        if declared is not None and declared != dataset.checksum:
            raise DatasetError("golden dataset checksum mismatch (possible tampering)")
        return dataset


def _case_from_dict(data: dict[str, Any]) -> GoldenCase:
    if not data.get("query"):
        raise DatasetError("golden case missing query")
    return GoldenCase(
        id=str(data["id"]),
        query=str(data["query"]),
        category=str(data["category"]),
        language=str(data.get("language", "en")),
        should_answer=bool(data["should_answer"]),
        expected_document_titles=list(data.get("expected_document_titles", []) or []),
        expected_sections=list(data.get("expected_sections", []) or []),
        expected_answer_contains=list(data.get("expected_answer_contains", []) or []),
        expected_citations=list(data.get("expected_citations", []) or []),
        expected_reasoning_path=list(data.get("expected_reasoning_path", []) or []),
        relevant_chunk_ids=list(data.get("relevant_chunk_ids", []) or []),
        forbidden_chunk_ids=list(data.get("forbidden_chunk_ids", []) or []),
    )


def dataset_checksum(cases: list[GoldenCase]) -> str:
    canonical = json.dumps(
        [asdict(c) for c in sorted(cases, key=lambda c: c.id)],
        ensure_ascii=False,
        sort_keys=True,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


_REASONING_PATH = ["retrieval", "reranking", "context", "generation"]


def generate_golden_dataset(
    size: int, *, seed: int = 0, name: str = "synthetic", version: str = "synthetic-v1"
) -> GoldenDataset:
    """Deterministically build `size` golden cases. Reproducible for a given seed."""
    rng = random.Random(seed)
    cases: list[GoldenCase] = []
    unknown_every = 10  # ~10% unknown questions
    for i in range(size):
        if i % unknown_every == unknown_every - 1:
            query = _UNKNOWN_QUERIES[rng.randrange(len(_UNKNOWN_QUERIES))]
            cases.append(
                GoldenCase(
                    id=f"unknown-{i}",
                    query=query,
                    category="unknown",
                    language="en",
                    should_answer=False,
                    expected_reasoning_path=["retrieval"],
                )
            )
            continue
        category = CATEGORIES[i % len(CATEGORIES)]
        language = LANGUAGES[(i // len(CATEGORIES)) % len(LANGUAGES)]
        query = _TEMPLATES[category][language]
        cases.append(
            GoldenCase(
                id=f"{category}-{language}-{i}",
                query=query,
                category=category,
                language=language,
                should_answer=True,
                expected_document_titles=[f"{category.title()} Policy"],
                expected_sections=["1"],
                expected_reasoning_path=list(_REASONING_PATH),
            )
        )
    return GoldenDataset(name=name, version=version, cases=cases)
