"""Academic Hierarchy and Teacher Assignment Services.

Orchestrates creation and validation of the academic structure, assignment of
teachers to subjects, subject transfers, and assignment status changes. Logs
append-only history and emits performance/observability metrics.
"""

from __future__ import annotations

import time
import uuid
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppError, ConflictError, NotFoundError
from app.iam.metrics import (
    record_assignment_event,
    record_department_created,
    record_repository_latency,
    record_semester_created,
    record_subject_created,
    record_transfer,
    record_validation_failure,
)
from app.models.academic import (
    AssignmentHistory,
    Department,
    Institution,
    Semester,
    Subject,
    TeacherAssignment,
)
from app.models.enums import UserRole
from app.repositories.academic import (
    AssignmentHistoryRepository,
    DepartmentRepository,
    InstitutionRepository,
    SemesterRepository,
    SubjectRepository,
    TeacherAssignmentRepository,
)
from app.repositories.user import UserRepository


class AcademicHierarchyService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._inst_repo = InstitutionRepository(session)
        self._dept_repo = DepartmentRepository(session)
        self._sem_repo = SemesterRepository(session)
        self._sub_repo = SubjectRepository(session)

    async def create_institution(self, code: str, name: str, short_name: str) -> Institution:
        # Internal helper for testing/seeding
        inst = Institution(code=code, name=name, short_name=short_name, active=True)
        return await self._inst_repo.add(inst)

    async def create_department(
        self, institution_id: uuid.UUID, code: str, name: str
    ) -> Department:
        start = time.perf_counter()

        # 1. Validate institution exists and is active
        t_start = time.perf_counter()
        institution = await self._inst_repo.get_by_id(institution_id)
        record_repository_latency(
            "InstitutionRepository", "get_by_id", (time.perf_counter() - t_start) * 1000.0
        )

        if not institution:
            record_validation_failure("institution_not_found", {"institution_id": institution_id})
            raise NotFoundError(f"Institution {institution_id} not found.")
        if not institution.active:
            record_validation_failure("institution_inactive", {"institution_id": institution_id})
            raise AppError("Institution is inactive.", status_code=400)

        # 2. Prevent duplicates inside the institution
        t_start = time.perf_counter()
        existing = await self._dept_repo.get_by_code(institution_id, code)
        record_repository_latency(
            "DepartmentRepository", "get_by_code", (time.perf_counter() - t_start) * 1000.0
        )

        if existing:
            record_validation_failure(
                "duplicate_department", {"institution_id": institution_id, "code": code}
            )
            raise ConflictError(f"Department code '{code}' already exists in this institution.")

        department = Department(institution_id=institution_id, code=code, name=name, active=True)

        t_start = time.perf_counter()
        saved = await self._dept_repo.add(department)
        record_repository_latency(
            "DepartmentRepository", "add", (time.perf_counter() - t_start) * 1000.0
        )

        latency_ms = (time.perf_counter() - start) * 1000.0
        record_department_created(saved.id, saved.code, saved.institution_id, latency_ms)
        return saved

    async def create_semester(
        self, institution_id: uuid.UUID, department_id: uuid.UUID, number: int, title: str
    ) -> Semester:
        start = time.perf_counter()

        # 1. Validate department exists and is active
        t_start = time.perf_counter()
        department = await self._dept_repo.get_by_id(department_id)
        record_repository_latency(
            "DepartmentRepository", "get_by_id", (time.perf_counter() - t_start) * 1000.0
        )

        if not department:
            record_validation_failure("department_not_found", {"department_id": department_id})
            raise NotFoundError(f"Department {department_id} not found.")
        if not department.active:
            record_validation_failure("department_inactive", {"department_id": department_id})
            raise AppError("Department is deleted/inactive.", status_code=400)

        # 2. Enforce institution consistency
        if department.institution_id != institution_id:
            record_validation_failure(
                "institution_mismatch",
                {"department_institution": department.institution_id, "given": institution_id},
            )
            raise AppError("Department belongs to a different institution.", status_code=400)

        # 3. Prevent duplicate semester number inside department
        t_start = time.perf_counter()
        existing = await self._sem_repo.get_by_number(department_id, number)
        record_repository_latency(
            "SemesterRepository", "get_by_number", (time.perf_counter() - t_start) * 1000.0
        )

        if existing:
            record_validation_failure(
                "duplicate_semester", {"department_id": department_id, "number": number}
            )
            raise ConflictError(f"Semester number {number} already exists in this department.")

        semester = Semester(
            institution_id=institution_id,
            department_id=department_id,
            number=number,
            title=title,
            active=True,
        )

        t_start = time.perf_counter()
        saved = await self._sem_repo.add(semester)
        record_repository_latency(
            "SemesterRepository", "add", (time.perf_counter() - t_start) * 1000.0
        )

        latency_ms = (time.perf_counter() - start) * 1000.0
        record_semester_created(saved.id, saved.number, saved.department_id, latency_ms)
        return saved

    async def create_subject(
        self,
        institution_id: uuid.UUID,
        department_id: uuid.UUID,
        semester_id: uuid.UUID,
        subject_code: str,
        subject_name: str,
        credits: int,
    ) -> Subject:
        start = time.perf_counter()

        # 1. Validate semester exists and is active
        t_start = time.perf_counter()
        semester = await self._sem_repo.get_by_id(semester_id)
        record_repository_latency(
            "SemesterRepository", "get_by_id", (time.perf_counter() - t_start) * 1000.0
        )

        if not semester:
            record_validation_failure("semester_not_found", {"semester_id": semester_id})
            raise NotFoundError(f"Semester {semester_id} not found.")
        if not semester.active:
            record_validation_failure("semester_inactive", {"semester_id": semester_id})
            raise AppError("Semester is expired/inactive.", status_code=400)

        # 2. Enforce consistency
        if semester.department_id != department_id or semester.institution_id != institution_id:
            record_validation_failure(
                "hierarchy_mismatch",
                {
                    "semester_department": semester.department_id,
                    "semester_institution": semester.institution_id,
                    "given_dept": department_id,
                    "given_inst": institution_id,
                },
            )
            raise AppError("Invalid hierarchy path for semester.", status_code=400)

        # 3. Prevent duplicate subject code inside department
        t_start = time.perf_counter()
        existing = await self._sub_repo.get_by_code(department_id, subject_code)
        record_repository_latency(
            "SubjectRepository", "get_by_code", (time.perf_counter() - t_start) * 1000.0
        )

        if existing:
            record_validation_failure(
                "duplicate_subject", {"department_id": department_id, "code": subject_code}
            )
            raise ConflictError(f"Subject code '{subject_code}' already exists in this department.")

        subject = Subject(
            institution_id=institution_id,
            department_id=department_id,
            semester_id=semester_id,
            subject_code=subject_code,
            subject_name=subject_name,
            credits=credits,
            active=True,
        )

        t_start = time.perf_counter()
        saved = await self._sub_repo.add(subject)
        record_repository_latency(
            "SubjectRepository", "add", (time.perf_counter() - t_start) * 1000.0
        )

        latency_ms = (time.perf_counter() - start) * 1000.0
        record_subject_created(saved.id, saved.subject_code, saved.semester_id, latency_ms)
        return saved

    async def validate_hierarchy(
        self,
        institution_id: uuid.UUID,
        department_id: uuid.UUID,
        semester_id: uuid.UUID,
        subject_id: uuid.UUID,
    ) -> None:
        # Validate that the entire hierarchy is valid, matches paths, and all nodes are active.
        t_start = time.perf_counter()
        subject = await self._sub_repo.get_by_id(subject_id)
        record_repository_latency(
            "SubjectRepository", "get_by_id", (time.perf_counter() - t_start) * 1000.0
        )

        if not subject:
            record_validation_failure("subject_not_found", {"subject_id": subject_id})
            raise NotFoundError(f"Subject {subject_id} not found.")

        if not subject.active:
            record_validation_failure("subject_inactive", {"subject_id": subject_id})
            raise AppError("Subject is inactive.", status_code=400)

        if (
            subject.semester_id != semester_id
            or subject.department_id != department_id
            or subject.institution_id != institution_id
        ):
            record_validation_failure(
                "hierarchy_validation_failed",
                {
                    "subject_id": subject_id,
                    "institution_id": institution_id,
                    "department_id": department_id,
                    "semester_id": semester_id,
                },
            )
            raise AppError("Invalid academic hierarchy path.", status_code=400)

        # Retrieve nodes to verify active states
        t_start = time.perf_counter()
        semester = await self._sem_repo.get_by_id(semester_id)
        record_repository_latency(
            "SemesterRepository", "get_by_id", (time.perf_counter() - t_start) * 1000.0
        )

        if not semester or not semester.active:
            record_validation_failure("semester_expired", {"semester_id": semester_id})
            raise AppError("Semester is inactive or expired.", status_code=400)

        t_start = time.perf_counter()
        department = await self._dept_repo.get_by_id(department_id)
        record_repository_latency(
            "DepartmentRepository", "get_by_id", (time.perf_counter() - t_start) * 1000.0
        )

        if not department or not department.active:
            record_validation_failure("department_deleted", {"department_id": department_id})
            raise AppError("Department is deleted or inactive.", status_code=400)

        t_start = time.perf_counter()
        institution = await self._inst_repo.get_by_id(institution_id)
        record_repository_latency(
            "InstitutionRepository", "get_by_id", (time.perf_counter() - t_start) * 1000.0
        )

        if not institution or not institution.active:
            record_validation_failure("institution_inactive", {"institution_id": institution_id})
            raise AppError("Institution is inactive.", status_code=400)


class TeacherAssignmentService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._user_repo = UserRepository(session)
        self._sub_repo = SubjectRepository(session)
        self._assign_repo = TeacherAssignmentRepository(session)
        self._history_repo = AssignmentHistoryRepository(session)
        self._hierarchy_service = AcademicHierarchyService(session)

    async def assign_teacher(
        self,
        actor_id: uuid.UUID,
        teacher_id: uuid.UUID,
        subject_id: uuid.UUID,
        effective_from: datetime,
        effective_to: datetime | None = None,
        reason: str = "Initial assignment",
    ) -> TeacherAssignment:
        start = time.perf_counter()

        # 1. Validate subject exists and is active
        t_start = time.perf_counter()
        subject = await self._sub_repo.get_by_id(subject_id)
        record_repository_latency(
            "SubjectRepository", "get_by_id", (time.perf_counter() - t_start) * 1000.0
        )

        if not subject:
            record_validation_failure("subject_not_found", {"subject_id": subject_id})
            raise NotFoundError(f"Subject {subject_id} not found.")
        if not subject.active:
            record_validation_failure("subject_inactive", {"subject_id": subject_id})
            raise AppError("Subject is inactive.", status_code=400)

        # 2. Validate hierarchy is active and consistent
        await self._hierarchy_service.validate_hierarchy(
            subject.institution_id, subject.department_id, subject.semester_id, subject_id
        )

        # 3. Validate teacher exists and is active
        t_start = time.perf_counter()
        teacher = await self._user_repo.get_by_id(teacher_id)
        record_repository_latency(
            "UserRepository", "get_by_id", (time.perf_counter() - t_start) * 1000.0
        )

        if not teacher:
            record_validation_failure("teacher_not_found", {"teacher_id": teacher_id})
            raise NotFoundError(f"Teacher {teacher_id} not found.")
        if not teacher.is_active:
            record_validation_failure("teacher_inactive", {"teacher_id": teacher_id})
            raise AppError("Teacher is inactive.", status_code=400)
        if teacher.role not in (UserRole.TEACHER, UserRole.FACULTY):
            record_validation_failure(
                "invalid_role", {"teacher_id": teacher_id, "role": teacher.role}
            )
            raise AppError("User does not hold teacher role.", status_code=400)

        # 4. Reject Cross-institution assignment
        if teacher.institution_id != subject.institution_id:
            record_validation_failure(
                "cross_institution",
                {
                    "teacher_institution": teacher.institution_id,
                    "subject_institution": subject.institution_id,
                },
            )
            raise AppError("Cannot assign a teacher from a different institution.", status_code=400)

        # 5. Prevent duplicate active assignments
        t_start = time.perf_counter()
        existing = await self._assign_repo.get_active_by_teacher_and_subject(teacher_id, subject_id)
        record_repository_latency(
            "TeacherAssignmentRepository",
            "get_active_by_teacher_and_subject",
            (time.perf_counter() - t_start) * 1000.0,
        )

        if existing:
            record_validation_failure(
                "duplicate_assignment", {"teacher_id": teacher_id, "subject_id": subject_id}
            )
            raise AppError("Teacher is already assigned to this subject.", status_code=400)

        assignment = TeacherAssignment(
            institution_id=subject.institution_id,
            teacher_id=teacher_id,
            subject_id=subject_id,
            assigned_by=actor_id,
            effective_from=effective_from,
            effective_to=effective_to,
            active=True,
        )

        t_start = time.perf_counter()
        saved = await self._assign_repo.add(assignment)
        record_repository_latency(
            "TeacherAssignmentRepository", "add", (time.perf_counter() - t_start) * 1000.0
        )

        # 6. Log history
        history = AssignmentHistory(
            institution_id=saved.institution_id,
            assignment_id=saved.id,
            teacher_id=teacher_id,
            subject_id=subject_id,
            action="assignment",
            actor_id=actor_id,
            reason=reason,
        )
        t_start = time.perf_counter()
        await self._history_repo.add(history)
        record_repository_latency(
            "AssignmentHistoryRepository", "add", (time.perf_counter() - t_start) * 1000.0
        )

        latency_ms = (time.perf_counter() - start) * 1000.0
        record_assignment_event("assignment", saved.id, teacher_id, subject_id, latency_ms)
        return saved

    async def remove_assignment(
        self, actor_id: uuid.UUID, assignment_id: uuid.UUID, reason: str
    ) -> None:
        start = time.perf_counter()

        t_start = time.perf_counter()
        assignment = await self._assign_repo.get_by_id(assignment_id)
        record_repository_latency(
            "TeacherAssignmentRepository", "get_by_id", (time.perf_counter() - t_start) * 1000.0
        )

        if not assignment:
            record_validation_failure("assignment_not_found", {"assignment_id": assignment_id})
            raise NotFoundError(f"Assignment {assignment_id} not found.")

        if not assignment.active:
            record_validation_failure(
                "assignment_already_inactive", {"assignment_id": assignment_id}
            )
            raise AppError("Assignment is already inactive.", status_code=400)

        # Soft delete assignment
        assignment.active = False
        assignment.effective_to = datetime.now(UTC)

        # Log history
        history = AssignmentHistory(
            institution_id=assignment.institution_id,
            assignment_id=assignment.id,
            teacher_id=assignment.teacher_id,
            subject_id=assignment.subject_id,
            action="removal",
            actor_id=actor_id,
            reason=reason,
        )
        t_start = time.perf_counter()
        await self._history_repo.add(history)
        record_repository_latency(
            "AssignmentHistoryRepository", "add", (time.perf_counter() - t_start) * 1000.0
        )

        latency_ms = (time.perf_counter() - start) * 1000.0
        record_assignment_event(
            "removal", assignment.id, assignment.teacher_id, assignment.subject_id, latency_ms
        )

    async def transfer_subject(
        self,
        actor_id: uuid.UUID,
        subject_id: uuid.UUID,
        from_teacher_id: uuid.UUID,
        to_teacher_id: uuid.UUID,
        effective_from: datetime,
        effective_to: datetime | None = None,
        reason: str = "Transfer",
    ) -> TeacherAssignment:
        start = time.perf_counter()

        # 1. Get active assignment of old teacher
        t_start = time.perf_counter()
        old_assignment = await self._assign_repo.get_active_by_teacher_and_subject(
            from_teacher_id, subject_id
        )
        record_repository_latency(
            "TeacherAssignmentRepository",
            "get_active_by_teacher_and_subject",
            (time.perf_counter() - t_start) * 1000.0,
        )

        if not old_assignment:
            record_validation_failure(
                "active_assignment_not_found",
                {"teacher_id": from_teacher_id, "subject_id": subject_id},
            )
            raise NotFoundError("No active assignment found for old teacher and subject.")

        # 2. Deactivate the old assignment
        old_assignment.active = False
        old_assignment.effective_to = effective_from

        # 3. Create the new assignment for the new teacher
        new_assignment = await self.assign_teacher(
            actor_id=actor_id,
            teacher_id=to_teacher_id,
            subject_id=subject_id,
            effective_from=effective_from,
            effective_to=effective_to,
            reason=f"Transferred from teacher {from_teacher_id}. {reason}",
        )

        # 4. Log transfer event in history
        history = AssignmentHistory(
            institution_id=old_assignment.institution_id,
            assignment_id=old_assignment.id,
            teacher_id=from_teacher_id,
            subject_id=subject_id,
            action="transfer",
            actor_id=actor_id,
            reason=f"Transferred subject to teacher {to_teacher_id}. {reason}",
        )
        t_start = time.perf_counter()
        await self._history_repo.add(history)
        record_repository_latency(
            "AssignmentHistoryRepository", "add", (time.perf_counter() - t_start) * 1000.0
        )

        # Log removal history for old teacher
        old_history_removal = AssignmentHistory(
            institution_id=old_assignment.institution_id,
            assignment_id=old_assignment.id,
            teacher_id=from_teacher_id,
            subject_id=subject_id,
            action="removal",
            actor_id=actor_id,
            reason=f"Subject transferred to teacher {to_teacher_id}. {reason}",
        )
        await self._history_repo.add(old_history_removal)

        latency_ms = (time.perf_counter() - start) * 1000.0
        record_transfer(subject_id, from_teacher_id, to_teacher_id, latency_ms)
        return new_assignment

    async def expire_assignment(
        self, actor_id: uuid.UUID, assignment_id: uuid.UUID, reason: str = "Expired"
    ) -> None:
        start = time.perf_counter()

        t_start = time.perf_counter()
        assignment = await self._assign_repo.get_by_id(assignment_id)
        record_repository_latency(
            "TeacherAssignmentRepository", "get_by_id", (time.perf_counter() - t_start) * 1000.0
        )

        if not assignment:
            record_validation_failure("assignment_not_found", {"assignment_id": assignment_id})
            raise NotFoundError(f"Assignment {assignment_id} not found.")

        if not assignment.active:
            record_validation_failure(
                "assignment_already_inactive", {"assignment_id": assignment_id}
            )
            raise AppError("Assignment is already inactive.", status_code=400)

        assignment.active = False
        assignment.effective_to = datetime.now(UTC)

        history = AssignmentHistory(
            institution_id=assignment.institution_id,
            assignment_id=assignment.id,
            teacher_id=assignment.teacher_id,
            subject_id=assignment.subject_id,
            action="expiration",
            actor_id=actor_id,
            reason=reason,
        )
        t_start = time.perf_counter()
        await self._history_repo.add(history)
        record_repository_latency(
            "AssignmentHistoryRepository", "add", (time.perf_counter() - t_start) * 1000.0
        )

        latency_ms = (time.perf_counter() - start) * 1000.0
        record_assignment_event(
            "expiration", assignment.id, assignment.teacher_id, assignment.subject_id, latency_ms
        )

    async def reactivate_assignment(
        self,
        actor_id: uuid.UUID,
        assignment_id: uuid.UUID,
        effective_from: datetime,
        effective_to: datetime | None = None,
        reason: str = "Reactivated",
    ) -> TeacherAssignment:
        start = time.perf_counter()

        t_start = time.perf_counter()
        assignment = await self._assign_repo.get_by_id(assignment_id)
        record_repository_latency(
            "TeacherAssignmentRepository", "get_by_id", (time.perf_counter() - t_start) * 1000.0
        )

        if not assignment:
            record_validation_failure("assignment_not_found", {"assignment_id": assignment_id})
            raise NotFoundError(f"Assignment {assignment_id} not found.")

        if assignment.active:
            record_validation_failure("assignment_already_active", {"assignment_id": assignment_id})
            raise AppError("Assignment is already active.", status_code=400)

        # 1. Validate subject active
        t_start = time.perf_counter()
        subject = await self._sub_repo.get_by_id(assignment.subject_id)
        record_repository_latency(
            "SubjectRepository", "get_by_id", (time.perf_counter() - t_start) * 1000.0
        )

        if not subject or not subject.active:
            record_validation_failure("subject_inactive", {"subject_id": assignment.subject_id})
            raise AppError("Subject is inactive.", status_code=400)

        # 2. Validate teacher active
        t_start = time.perf_counter()
        teacher = await self._user_repo.get_by_id(assignment.teacher_id)
        record_repository_latency(
            "UserRepository", "get_by_id", (time.perf_counter() - t_start) * 1000.0
        )

        if not teacher or not teacher.is_active:
            record_validation_failure("teacher_inactive", {"teacher_id": assignment.teacher_id})
            raise AppError("Teacher is inactive.", status_code=400)

        # 3. Prevent duplicate active assignments
        t_start = time.perf_counter()
        existing = await self._assign_repo.get_active_by_teacher_and_subject(
            assignment.teacher_id, assignment.subject_id
        )
        record_repository_latency(
            "TeacherAssignmentRepository",
            "get_active_by_teacher_and_subject",
            (time.perf_counter() - t_start) * 1000.0,
        )

        if existing:
            record_validation_failure(
                "duplicate_assignment",
                {"teacher_id": assignment.teacher_id, "subject_id": assignment.subject_id},
            )
            raise AppError("Teacher is already actively assigned to this subject.", status_code=400)

        assignment.active = True
        assignment.effective_from = effective_from
        assignment.effective_to = effective_to
        assignment.assigned_by = actor_id

        history = AssignmentHistory(
            institution_id=assignment.institution_id,
            assignment_id=assignment.id,
            teacher_id=assignment.teacher_id,
            subject_id=assignment.subject_id,
            action="reactivation",
            actor_id=actor_id,
            reason=reason,
        )
        t_start = time.perf_counter()
        await self._history_repo.add(history)
        record_repository_latency(
            "AssignmentHistoryRepository", "add", (time.perf_counter() - t_start) * 1000.0
        )

        latency_ms = (time.perf_counter() - start) * 1000.0
        record_assignment_event(
            "reactivation",
            assignment.id,
            assignment.teacher_id,
            assignment.subject_id,
            latency_ms,
        )
        return assignment
