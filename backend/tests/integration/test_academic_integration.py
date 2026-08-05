"""Integration tests proving database-level constraints for academic hierarchy.

Directly bypasses the services layer to verify unique indexes and foreign key
constraints.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

import pytest
from app.models.academic import Department, Institution, Semester, Subject, TeacherAssignment
from app.models.enums import UserRole
from app.models.user import User
from sqlalchemy import event
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession


@event.listens_for(Engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):  # type: ignore
    try:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()
    except Exception:
        pass


@pytest.fixture
async def inst(db_session: AsyncSession) -> Institution:
    inst = Institution(code="UNI-INT", name="Integration U", short_name="IU", active=True)
    db_session.add(inst)
    await db_session.flush()
    return inst


@pytest.fixture
async def dept(db_session: AsyncSession, inst: Institution) -> Department:
    dept = Department(institution_id=inst.id, code="CS", name="Computer Science", active=True)
    db_session.add(dept)
    await db_session.flush()
    return dept


@pytest.fixture
async def sem(db_session: AsyncSession, dept: Department) -> Semester:
    sem = Semester(
        institution_id=dept.institution_id,
        department_id=dept.id,
        number=1,
        title="Fall 1",
        active=True,
    )
    db_session.add(sem)
    await db_session.flush()
    return sem


@pytest.fixture
async def sub(db_session: AsyncSession, sem: Semester) -> Subject:
    sub = Subject(
        institution_id=sem.institution_id,
        department_id=sem.department_id,
        semester_id=sem.id,
        subject_code="CS-101",
        subject_name="Intro to CS",
        credits=4,
        active=True,
    )
    db_session.add(sub)
    await db_session.flush()
    return sub


@pytest.fixture
async def teacher(db_session: AsyncSession, inst: Institution) -> User:
    u = User(
        email="teacher-int@uni.edu",
        full_name="Alice Int",
        role=UserRole.TEACHER,
        is_active=True,
        institution_id=inst.id,
    )
    db_session.add(u)
    await db_session.flush()
    return u


@pytest.fixture
async def admin(db_session: AsyncSession, inst: Institution) -> User:
    u = User(
        email="admin-int@uni.edu",
        full_name="Bob Int",
        role=UserRole.ADMIN,
        is_active=True,
        institution_id=inst.id,
    )
    db_session.add(u)
    await db_session.flush()
    return u


# --- Constraint Tests ---


async def test_duplicate_subject_code_rejected_in_same_department(
    db_session: AsyncSession, sem: Semester, sub: Subject
) -> None:
    # Adding another subject with the same subject_code in the same department must fail
    dup = Subject(
        institution_id=sem.institution_id,
        department_id=sem.department_id,
        semester_id=sem.id,
        subject_code="CS-101",  # Duplicate
        subject_name="Duplicate Name",
        credits=3,
        active=True,
    )
    db_session.add(dup)
    with pytest.raises(IntegrityError):
        await db_session.flush()


async def test_duplicate_active_teacher_assignments_rejected(
    db_session: AsyncSession, teacher: User, admin: User, sub: Subject
) -> None:
    now = datetime.now(UTC)
    assign1 = TeacherAssignment(
        institution_id=sub.institution_id,
        teacher_id=teacher.id,
        subject_id=sub.id,
        assigned_by=admin.id,
        effective_from=now,
        active=True,
    )
    db_session.add(assign1)
    await db_session.flush()

    # Second active assignment for the same teacher and subject must fail due to unique index
    assign2 = TeacherAssignment(
        institution_id=sub.institution_id,
        teacher_id=teacher.id,
        subject_id=sub.id,
        assigned_by=admin.id,
        effective_from=now,
        active=True,
    )
    db_session.add(assign2)
    with pytest.raises(IntegrityError):
        await db_session.flush()


async def test_duplicate_inactive_teacher_assignments_allowed(
    db_session: AsyncSession, teacher: User, admin: User, sub: Subject
) -> None:
    now = datetime.now(UTC)
    # First assignment is inactive
    assign1 = TeacherAssignment(
        institution_id=sub.institution_id,
        teacher_id=teacher.id,
        subject_id=sub.id,
        assigned_by=admin.id,
        effective_from=now,
        active=False,
    )
    db_session.add(assign1)
    await db_session.flush()

    # Adding a second assignment (can be active or inactive) is allowed since index is partial
    assign2 = TeacherAssignment(
        institution_id=sub.institution_id,
        teacher_id=teacher.id,
        subject_id=sub.id,
        assigned_by=admin.id,
        effective_from=now,
        active=True,
    )
    db_session.add(assign2)
    await db_session.flush()  # Should not raise


async def test_cross_institution_teacher_assignment_fk_rejected(
    db_session: AsyncSession, teacher: User, admin: User, sub: Subject
) -> None:
    now = datetime.now(UTC)

    # Let's try to create a teacher assignment with mismatched institution_id
    # teacher.institution_id is inst.id, but let's pass a different institution_id
    wrong_inst_id = uuid.uuid4()

    assign = TeacherAssignment(
        institution_id=wrong_inst_id,  # Mismatched!
        teacher_id=teacher.id,
        subject_id=sub.id,
        assigned_by=admin.id,
        effective_from=now,
        active=True,
    )
    db_session.add(assign)

    # This should violate the FK constraint on teacher_id + institution_id referencing users
    # or subject_id + institution_id referencing subjects
    with pytest.raises(IntegrityError):
        await db_session.flush()
