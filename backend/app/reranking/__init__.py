"""Cross-encoder reranking (Phase 6).

Reranking reorders the already-validated candidate set produced by the Hybrid
Retrieval Engine (Phase 5). It never retrieves, never introduces new candidates,
never bypasses governance, and never modifies evidence — it only decides which
of the already-valid candidates best answers the question (brief, Mission).

The package is layered like the retrieval package:

* `types`        — the domain vocabulary (no SQLAlchemy, no torch).
* `errors`       — failure taxonomy; recoverable failures fall back to the
                   Hybrid ordering, governance failures fail closed.
* `provider`     — the `CrossEncoderProvider` seam business logic depends on.
* `preparation`  — how a candidate becomes the passage the model scores.
* `calibration`  — raw logits → calibrated [0,1] scores + confidence (pure).
* `dedup`        — duplicate suppression (pure).
* `diversity`    — relevance-dominant MMR (pure).
* `metrics`      — structured metric records; never logs evidence.
* `evaluation`   — MRR/NDCG improvement + recall preservation harness.
"""
