-- Runs once on first initialization of the Postgres data volume
-- (mounted into /docker-entrypoint-initdb.d). Ensures the pgvector extension
-- exists so the database is retrieval-ready even before Alembic migrations run.
-- ADR-001 / docs/04_DATABASE.md. Alembic's 0001 migration also creates this
-- idempotently; both paths are safe.
CREATE EXTENSION IF NOT EXISTS vector;
