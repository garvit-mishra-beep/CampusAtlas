"""Data-access layer — the ONLY place SQLAlchemy queries live (docs/03 §4, §5).

Repositories are called exclusively from services, never from API routes, so
there is exactly one path to the database. They make no business decisions.
"""

from app.repositories.academic import (
    AssignmentHistoryRepository,
    DepartmentRepository,
    InstitutionRepository,
    SemesterRepository,
    SubjectRepository,
    TeacherAssignmentRepository,
)
from app.repositories.audit import AuditRepository
from app.repositories.document import DocumentRepository
from app.repositories.document_version import DocumentVersionRepository
from app.repositories.user import UserRepository

__all__ = [
    "AuditRepository",
    "DocumentRepository",
    "DocumentVersionRepository",
    "UserRepository",
    "InstitutionRepository",
    "DepartmentRepository",
    "SemesterRepository",
    "SubjectRepository",
    "TeacherAssignmentRepository",
    "AssignmentHistoryRepository",
]
