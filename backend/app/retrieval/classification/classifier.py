"""Query classifier for intent detection."""

import re
from enum import Enum
from typing import Optional


class QueryIntent(str, Enum):
    FACTUAL_LOOKUP = "factual_lookup"
    CONCEPTUAL = "conceptual"
    ADMINISTRATIVE = "administrative"
    UNKNOWN = "unknown"


def classify_query(query: str) -> QueryIntent:
    """
    Classify the query into one of the predefined intents using rule-based heuristics.

    Args:
        query: The user query string.

    Returns:
        QueryIntent enum value.
    """
    query_lower = query.lower().strip()

    # Administrative keywords
    admin_keywords = [
        "attendance", "attendance requirement", "attendance policy",
        "deadline", "due date", "exam schedule", "timetable", "schedule",
        "registration", "enroll", "enrollment", "fee", "tuition", "payment",
        "scholarship", "financial aid", "library hours", "library timing",
        "office hours", "contact", "email", "phone", "address", "location",
        "building", "room", "lab", "laboratory", "facility", "facilities",
        "calendar", "academic calendar", "semester", "term", "holiday",
        "break", "vacation", "graduation", "degree requirement", "prerequisite",
        "corequisite", "advising", "advisor", "course selection", "drop/add",
        "withdrawal", "incomplete", "grade", "grading", "transcript",
        "diploma", "certificate", "accreditation"
    ]

    # Factual lookup keywords (specific facts, definitions, etc.)
    factual_keywords = [
        "what is", "what are", "who is", "who are", "when is", "when are",
        "where is", "where are", "how many", "how much", "define", "definition",
        "meaning", "means", " stands for", "abbreviation", "acronym",
        "example", "examples", "list", "lists", "enumerate"
    ]

    # Conceptual questions (how, why, explain, compare, etc.)
    conceptual_keywords = [
        "how", "why", "explain", "describe", "compare", "contrast",
        "difference between", "similarities", "advantages", "disadvantages",
        "pros and cons", "benefits", "drawbacks", "impact", "effect",
        "influence", "relationship", "relationship between", "cause",
        "reason", "rationale", "principle", "theory", "concept", "model",
        "framework", "approach", "method", "technique", "process", "procedure",
        "steps", "step by step", "workflow", "pipeline"
    ]

    # Check for administrative
    if any(keyword in query_lower for keyword in admin_keywords):
        return QueryIntent.ADMINISTRATIVE

    # Check for factual
    if any(keyword in query_lower for keyword in factual_keywords):
        return QueryIntent.FACTUAL_LOOKUP

    # Check for conceptual
    if any(keyword in query_lower for keyword in conceptual_keywords):
        return QueryIntent.CONCEPTUAL

    # Default to unknown
    return QueryIntent.UNKNOWN