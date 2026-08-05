"""ORM models — the document domain and governance schema (docs/04_DATABASE.md).

Importing this package registers every model on `Base.metadata` (needed by
Alembic and by `create_all` in tests). The `chunks` table (docs/04 §1.3) is
implemented as of Phase 3C, minus its `vector`/`sparsevec` embedding columns —
those are inseparable from BGE-M3 and arrive in Phase 4.
"""

from app.models.admin import (
    AdminActionLog,
    DictionaryVersion,
    Feedback,
    PromptVersion,
    ScheduledTask,
)
from app.models.audit_log import AuditLog
from app.models.chunk import Chunk
from app.models.document import Document
from app.models.document_structure import DocumentStructure
from app.models.document_version import DocumentVersion
from app.models.enums import (
    AuditAction,
    AuditTargetType,
    ChunkType,
    LifecycleStatus,
    ProcessingStatus,
    SourceType,
    UserRole,
)
from app.models.evaluation_run import EvaluationRun
from app.models.learning import LearningArtifact, LearningArtifactEvent
from app.models.user import User
from app.models.relationship import KnowledgeGraphEdge
from app.models.academic import (
    Institution,
    Department,
    Semester,
    Subject,
    TeacherAssignment,
    AssignmentHistory,
)

__all__ = [
    "AdminActionLog",
    "AuditAction",
    "AuditLog",
    "AuditTargetType",
    "Chunk",
    "DictionaryVersion",
    "Feedback",
    "PromptVersion",
    "ScheduledTask",
    "ChunkType",
    "Document",
    "DocumentStructure",
    "DocumentVersion",
    "EvaluationRun",
    "LearningArtifact",
    "LearningArtifactEvent",
    "LifecycleStatus",
    "ProcessingStatus",
    "SourceType",
    "User",
    "UserRole",
    "KnowledgeGraphEdge",
    "Institution",
    "Department",
    "Semester",
    "Subject",
    "TeacherAssignment",
    "AssignmentHistory",
]
