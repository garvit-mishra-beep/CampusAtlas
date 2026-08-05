"""Database infrastructure: async engine, session factory, ORM declarative base.

Phase 1 provides connection management only — NO application tables (documents,
document_versions, chunks, audit_log from docs/04_DATABASE.md arrive in a later
phase). The declarative base lives here so Alembic autogenerate and future
models have a single metadata registry to attach to.
"""
