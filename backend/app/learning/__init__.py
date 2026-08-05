"""Learning Intelligence Engine (Milestone 2).

Transforms grounded academic knowledge into learning artifacts (quizzes,
flashcards, practice, assessment) WITHOUT modifying the RAG, grounding, citation,
observability, or evaluation platforms — it reuses them. Every artifact is
grounded in retrieved evidence and cited; unsupported items are rejected, never
fabricated.

There is no "Concept Engine" in this repository (audited), so the engine consumes
the general retrieval + context-assembly pipeline directly. Concept-graph-derived
metadata (concept_id, prerequisites, related concepts) is left optional until a
concept API exists.
"""
