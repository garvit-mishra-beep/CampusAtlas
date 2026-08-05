"""Academic Hierarchy repositories — persistence for academic entities.

Repositories only perform database CRUD operations, no business logic.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.academic import (
    AssignmentHistory,
    Department,
    Institution,
    Semester,
    Subject,
    TeacherAssignment,
)


class InstitutionRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, institution: Institution) -> Institution:
        self._session.add(institution)
        await self._session.flush()
        return institution

    async def get_by_id(self, institution_id: uuid.UUID) -> Institution | None:
        return await self._session.get(Institution, institution_id)

    async def get_by_code(self, code: str) -> Institution | None:
        stmt = select(Institution).where(Institution.code == code)
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()


class DepartmentRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, department: Department) -> Department:
        self._session.add(department)
        await self._session.flush()
        return department

    async def get_by_id(self, department_id: uuid.UUID) -> Department | None:
        return await self._session.get(Department, department_id)

    async def get_by_code(self, institution_id: uuid.UUID, code: str) -> Department | None:
        stmt = select(Department).where(
            Department.institution_id == institution_id, Department.code == code
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()


class SemesterRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, semester: Semester) -> Semester:
        self._session.add(semester)
        await self._session.flush()
        return semester

    async def get_by_id(self, semester_id: uuid.UUID) -> Semester | None:
        return await self._session.get(Semester, semester_id)

    async def get_by_number(self, department_id: uuid.UUID, number: int) -> Semester | None:
        stmt = select(Semester).where(
            Semester.department_id == department_id, Semester.number == number
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()


class SubjectRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, subject: Subject) -> Subject:
        self._session.add(subject)
        await self._session.flush()
        return subject

    async def get_by_id(self, subject_id: uuid.UUID) -> Subject | None:
        return await self._session.get(Subject, subject_id)

    async def get_by_code(self, department_id: uuid.UUID, code: str) -> Subject | None:
        stmt = select(Subject).where(
            Subject.department_id == department_id, Subject.subject_code == code
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()


class TeacherAssignmentRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, assignment: TeacherAssignment) -> TeacherAssignment:
        self._session.add(assignment)
        await self._session.flush()
        return assignment

    async def get_by_id(self, assignment_id: uuid.UUID) -> TeacherAssignment | None:
        return await self._session.get(TeacherAssignment, assignment_id)

    async def get_active_by_teacher_and_subject(
        self, teacher_id: uuid.UUID, subject_id: uuid.UUID
    ) -> TeacherAssignment | None:
        stmt = select(TeacherAssignment).where(
            TeacherAssignment.teacher_id == teacher_id,
            TeacherAssignment.subject_id == subject_id,
            TeacherAssignment.active.is_(True),
        )
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_active_subject_ids_by_teacher(
        self, teacher_id: uuid.UUID
    ) -> frozenset[uuid.UUID]:
        now = datetime.now(UTC)
        stmt = select(TeacherAssignment.subject_id).where(
            TeacherAssignment.teacher_id == teacher_id,
            TeacherAssignment.active.is_(True),
            TeacherAssignment.effective_from <= now,
            (TeacherAssignment.effective_to.is_(None)) | (TeacherAssignment.effective_to > now),
        )
        result = await self._session.execute(stmt)
        return frozenset(result.scalars().all())

    async def get_active_assignments_by_teacher(
        self, teacher_id: uuid.UUID
    ) -> list[TeacherAssignment]:
        now = datetime.now(UTC)
        stmt = select(TeacherAssignment).where(
            TeacherAssignment.teacher_id == teacher_id,
            TeacherAssignment.active.is_(True),
            TeacherAssignment.effective_from <= now,
            (TeacherAssignment.effective_to.is_(None)) | (TeacherAssignment.effective_to > now),
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())


class AssignmentHistoryRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, history: AssignmentHistory) -> AssignmentHistory:
        self._session.add(history)
        await self._session.flush()
        return history

    async def get_by_id(self, history_id: uuid.UUID) -> AssignmentHistory | None:
        return await self._session.get(AssignmentHistory, history_id)

    async def list_by_assignment(self, assignment_id: uuid.UUID) -> list[AssignmentHistory]:
        stmt = (
            select(AssignmentHistory)
            .where(AssignmentHistory.assignment_id == assignment_id)
            .order_by(AssignmentHistory.created_at.desc())
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def list_by_teacher(self, teacher_id: uuid.UUID) -> list[AssignmentHistory]:
        stmt = (
            select(AssignmentHistory)
            .where(AssignmentHistory.teacher_id == teacher_id)
            .order_by(AssignmentHistory.created_at.desc())
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    async def list_by_subject(self, subject_id: uuid.UUID) -> list[AssignmentHistory]:
        stmt = (
            select(AssignmentHistory)
            .where(AssignmentHistory.subject_id == subject_id)
            .order_by(AssignmentHistory.created_at.desc())
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())
