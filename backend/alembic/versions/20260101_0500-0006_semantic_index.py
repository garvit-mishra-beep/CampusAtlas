"""semantic indexing: embeddings, FTS, and index-construction statuses

Phase 4 (Semantic Indexing):
  * expands `processing_status` with `embedding`, `indexing`, `ready_for_retrieval`
    (brief §10 — READY_FOR_RETRIEVAL is ingestion's terminal success state);
  * adds the embedding columns from docs/04 §1.3 (`dense_embedding` vector(N),
    `sparse_embedding` sparsevec(N)) plus the provenance columns brief §4 needs;
  * adds `search_vector`, a GENERATED tsvector so full-text can never drift from
    `content` (brief §9 consistency, enforced by the schema not by code);
  * builds the indexes: HNSW on dense (cosine, per docs/05 §3.1), HNSW on sparse
    (inner product, per docs/05 §3.1), GIN on the tsvector.

NOTE (ADR-006): the brief asks for a "GIN index for sparse". pgvector's
`sparsevec` is not GIN-indexable — GIN belongs to the tsvector. Sparse takes an
HNSW index with `sparsevec_ip_ops`, which is also what docs/05 §3.1's
inner-product similarity requires.

`search_vector` is an AUXILIARY index with no retrieval role. Phase 5 must not
add it as a third RRF leg without a new ADR (ADR-004 assumes exactly two ranked
lists).

Reversible. Enum values cannot be dropped by Postgres, so the new
`processing_status` labels remain on downgrade (see migration 0003's note).

Revision ID: 0006_semantic_index
Revises: 0005_chunks
Create Date: 2026-01-01 05:00:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from app.core.config import get_settings

# revision identifiers, used by Alembic.
revision: str = "0006_semantic_index"
down_revision: str | None = "0005_chunks"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_EMBEDDING = get_settings().embedding

# Weighted full-text vector (brief §5): heading A, section path B, content C,
# document metadata D. `simple` (no stemming) because the corpus is multilingual
# (PRD; BGE-M3 is multilingual) — a per-row language config would make the
# expression non-IMMUTABLE and therefore ungeneratable.
_SEARCH_VECTOR_EXPR = (
    "setweight(to_tsvector('simple', coalesce(section_heading, '')), 'A') || "
    "setweight(to_tsvector('simple', coalesce(section_path, '')), 'B') || "
    "setweight(to_tsvector('simple', coalesce(content, '')), 'C') || "
    "setweight(to_tsvector('simple', coalesce(department, '')), 'D')"
)


def upgrade() -> None:
    for value in ("embedding", "indexing", "ready_for_retrieval"):
        op.execute(f"ALTER TYPE processing_status ADD VALUE IF NOT EXISTS '{value}'")

    # `vector` extension is created by migration 0001 (ADR-001).
    op.execute(f"ALTER TABLE chunks ADD COLUMN dense_embedding vector({_EMBEDDING.dense_dim})")
    op.execute(f"ALTER TABLE chunks ADD COLUMN sparse_embedding sparsevec({_EMBEDDING.sparse_dim})")

    op.add_column("chunks", sa.Column("embedding_model", sa.String(length=128), nullable=True))
    op.add_column("chunks", sa.Column("embedding_version", sa.String(length=32), nullable=True))
    op.add_column("chunks", sa.Column("embedded_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("chunks", sa.Column("token_count", sa.Integer(), nullable=True))
    op.add_column("chunks", sa.Column("embedding_checksum", sa.String(length=64), nullable=True))

    # Generated: the database recomputes it on every content change, so FTS and
    # the row can never disagree.
    op.execute(
        f"ALTER TABLE chunks ADD COLUMN search_vector tsvector "
        f"GENERATED ALWAYS AS ({_SEARCH_VECTOR_EXPR}) STORED"
    )

    op.execute(
        "CREATE INDEX ix_chunks_dense_embedding_hnsw ON chunks "
        "USING hnsw (dense_embedding vector_cosine_ops)"
    )
    op.execute(
        "CREATE INDEX ix_chunks_sparse_embedding_hnsw ON chunks "
        "USING hnsw (sparse_embedding sparsevec_ip_ops)"
    )
    op.execute("CREATE INDEX ix_chunks_search_vector_gin ON chunks USING gin (search_vector)")

    # Reuse lookup for incremental indexing (brief §8): "has this exact text
    # already been embedded by this model+version?"
    op.create_index(
        "ix_chunks_embedding_reuse",
        "chunks",
        ["embedding_checksum", "embedding_model", "embedding_version"],
    )


def downgrade() -> None:
    op.drop_index("ix_chunks_embedding_reuse", table_name="chunks")
    op.execute("DROP INDEX IF EXISTS ix_chunks_search_vector_gin")
    op.execute("DROP INDEX IF EXISTS ix_chunks_sparse_embedding_hnsw")
    op.execute("DROP INDEX IF EXISTS ix_chunks_dense_embedding_hnsw")

    op.drop_column("chunks", "search_vector")
    op.drop_column("chunks", "embedding_checksum")
    op.drop_column("chunks", "token_count")
    op.drop_column("chunks", "embedded_at")
    op.drop_column("chunks", "embedding_version")
    op.drop_column("chunks", "embedding_model")
    op.drop_column("chunks", "sparse_embedding")
    op.drop_column("chunks", "dense_embedding")
    # `embedding` / `indexing` / `ready_for_retrieval` remain on processing_status —
    # Postgres has no supported ALTER TYPE ... DROP VALUE (see migration 0003).
