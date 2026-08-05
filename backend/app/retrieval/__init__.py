"""Hybrid Retrieval Engine (Phase 5).

Turns a question into a ranked list of governed evidence chunks:

    Question → dense leg ‖ sparse leg  (each governance- + metadata-filtered
    in-query) → RRF fusion → candidate validation → ranked candidate set.

Governance is applied inside every retrieval leg (docs/04 §3.2), never as a
post-filter, and re-asserted after fusion. This phase ends at the ranked
candidate list — no reranking, no context assembly, no generation.
"""
