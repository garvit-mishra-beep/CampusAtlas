"""Domain enumerations.

These map directly to the enum columns in docs/04_DATABASE.md. Values are the
lowercase strings persisted in the database; a `values_callable` on the
SQLAlchemy `Enum` (see each model) ensures the DB stores `.value`, not the
member name.
"""

from __future__ import annotations

from enum import StrEnum


class UserRole(StrEnum):
    """Access roles. Phase 16 adds SUPER_ADMIN and TEACHER for the IAM layer;
    FACULTY is retained as a legacy alias of TEACHER for backward compatibility."""

    STUDENT = "student"
    FACULTY = "faculty"  # legacy — treated as TEACHER by the policy engine
    TEACHER = "teacher"
    ADMIN = "admin"
    SUPER_ADMIN = "super_admin"


class SourceType(StrEnum):
    """Knowledge Model categories (PRD §7, docs/04 §1.1)."""

    REGULATION = "regulation"
    POLICY = "policy"
    CIRCULAR = "circular"
    NOTICE = "notice"
    FEE_SCHEDULE = "fee_schedule"
    DEPT_ADMIN_NOTICE = "dept_admin_notice"


class LifecycleStatus(StrEnum):
    """Document version lifecycle (PRD §11, docs/04 §1.2, §3.1).

    Forward-only: draft → active → (superseded | retired). `superseded` and
    `retired` are terminal — there is no documented reactivation transition.
    """

    DRAFT = "draft"
    ACTIVE = "active"
    SUPERSEDED = "superseded"
    RETIRED = "retired"


class AuditAction(StrEnum):
    """Governance actions recorded in the audit trail.

    Extends docs/04 §1.4's `{upload, replace, retire, delete, query}` to cover
    every lifecycle transition distinctly (docs/03 §5 requires auditing each
    lifecycle_status change), which the original enum could not represent —
    notably the draft→active publish. Mapping: upload→VERSION_CREATED,
    replace→VERSION_SUPERSEDED, retire→VERSION_RETIRED, plus the previously
    missing VERSION_PUBLISHED and DOCUMENT_CREATED. `query` is deferred to a
    later phase. VERSION_DELETED (Phase 3A) covers `delete` — but only ever for
    a draft version; deleting a published version is not a governance action
    this system permits.
    """

    DOCUMENT_CREATED = "document_created"
    VERSION_CREATED = "version_created"
    VERSION_PUBLISHED = "version_published"
    VERSION_SUPERSEDED = "version_superseded"
    VERSION_RETIRED = "version_retired"
    VERSION_DELETED = "version_deleted"
    UPLOAD_REJECTED = "upload_rejected"
    UPLOAD_UNAUTHORIZED = "upload_unauthorized"
    VALIDATION_FAILED = "validation_failed"
    USER_CREATED = "user_created"
    ROLE_UPDATED = "role_updated"
    USER_SUSPENDED = "user_suspended"
    USER_ACTIVATED = "user_activated"
    USER_DELETED = "user_deleted"


class ProcessingStatus(StrEnum):
    """Ingestion/processing status of an uploaded file (Phase 3A brief §13).

    Distinct from `LifecycleStatus`: lifecycle is a governance axis (is this
    version allowed to be served?), processing is an operational axis (has the
    ingestion pipeline finished with this file yet?). Referenced but not
    enumerated in docs/04; docs/05 §1 confirms a `processing_status` flag is
    expected.

    Phase 3B/3C pipeline (Phase 3C brief §16):
        UPLOADED → QUEUED → PARSING → NORMALIZING → PARSED
                 → CHUNKING → READY_FOR_EMBEDDING
                                                  ↘ FAILED
    `PROCESSING` / `COMPLETED` are legacy from Phase 3A's placeholder worker and
    are no longer written by any flow (Postgres cannot drop an enum value; they
    remain as harmless labels — see migration 0003's downgrade note).
    """

    UPLOADED = "uploaded"
    QUEUED = "queued"
    # Phase 3A legacy (unused going forward) — kept for enum stability.
    PROCESSING = "processing"
    COMPLETED = "completed"
    # Phase 3B parsing pipeline states.
    PARSING = "parsing"
    NORMALIZING = "normalizing"
    PARSED = "parsed"
    # Phase 3C chunking states (brief §16). READY_FOR_EMBEDDING is the terminal
    # success state of ingestion; Phase 4 picks the corpus up from here.
    CHUNKING = "chunking"
    READY_FOR_EMBEDDING = "ready_for_embedding"
    # Phase 4 semantic indexing states (brief §10). READY_FOR_RETRIEVAL is the
    # terminal success state: the corpus is fully indexed.
    EMBEDDING = "embedding"
    INDEXING = "indexing"
    READY_FOR_RETRIEVAL = "ready_for_retrieval"
    FAILED = "failed"

    @property
    def is_terminal(self) -> bool:
        return self in (ProcessingStatus.READY_FOR_RETRIEVAL, ProcessingStatus.FAILED)

    @property
    def is_indexed(self) -> bool:
        return self is ProcessingStatus.READY_FOR_RETRIEVAL


class ChunkType(StrEnum):
    """Semantic category of a chunk (Phase 3C brief §5).

    Later phases may route different types through different retrieval
    strategies (e.g. a TABLE chunk is matched very differently from a RULE).
    Classification is heuristic and additive — an unclassifiable chunk is a
    PARAGRAPH, never dropped.
    """

    PARAGRAPH = "paragraph"
    HEADING = "heading"
    TABLE = "table"
    LIST = "list"
    NOTICE = "notice"
    DEFINITION = "definition"
    RULE = "rule"
    EXCEPTION = "exception"
    APPENDIX = "appendix"


class AuditTargetType(StrEnum):
    """Disambiguates the polymorphic `audit_log.target_id` (stored in the
    `metadata` jsonb per docs/04, not as a separate column)."""

    DOCUMENT = "document"
    DOCUMENT_VERSION = "document_version"
    USER = "user"
