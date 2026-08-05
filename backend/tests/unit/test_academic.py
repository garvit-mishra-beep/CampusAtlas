"""Unit tests for the Academic Hierarchy and Teacher Assignment Services.

Tests cover:
- Institution, Department, Semester, and Subject creation.
- Teacher assignments, duplicate active assignment rejection, and cross-institution rejection.
- Expiration, reactivation, and transfer workflows.
- Appendix/audit log integrity.
- Principal dynamic assignment resolving and policy engine integrations.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from app.core.exceptions import AppError, ConflictError, NotFoundError
from app.iam.auth_provider import ActorHeaderAuthProvider
from app.iam.policy import PolicyEngine
from app.models.academic import (
    Department,
    Institution,
    Semester,
    Subject,
)
from app.models.enums import UserRole
from app.models.user import User
from app.repositories.academic import (
    AssignmentHistoryRepository,
    DepartmentRepository,
    InstitutionRepository,
    TeacherAssignmentRepository,
)
from app.services.academic import AcademicHierarchyService, TeacherAssignmentService
from sqlalchemy.ext.asyncio import AsyncSession


@pytest.fixture
async def seeded_inst(db_session: AsyncSession) -> Institution:
    service = AcademicHierarchyService(db_session)
    inst = await service.create_institution(
        code="UNI-001", name="Global University", short_name="Global U"
    )
    await db_session.commit()
    return inst


@pytest.fixture
async def seeded_dept(db_session: AsyncSession, seeded_inst: Institution) -> Department:
    service = AcademicHierarchyService(db_session)
    dept = await service.create_department(seeded_inst.id, "CS", "Computer Science")
    await db_session.commit()
    return dept


@pytest.fixture
async def seeded_sem(db_session: AsyncSession, seeded_dept: Department) -> Semester:
    service = AcademicHierarchyService(db_session)
    sem = await service.create_semester(seeded_dept.institution_id, seeded_dept.id, 1, "Fall 2026")
    await db_session.commit()
    return sem


@pytest.fixture
async def seeded_sub(db_session: AsyncSession, seeded_sem: Semester) -> Subject:
    service = AcademicHierarchyService(db_session)
    sub = await service.create_subject(
        seeded_sem.institution_id,
        seeded_sem.department_id,
        seeded_sem.id,
        "CS-101",
        "Intro to CS",
        4,
    )
    await db_session.commit()
    return sub


@pytest.fixture
async def active_teacher(db_session: AsyncSession, seeded_inst: Institution) -> User:
    teacher = User(
        email="teacher@uni.edu",
        full_name="Prof. Alice",
        role=UserRole.TEACHER,
        is_active=True,
        institution_id=seeded_inst.id,
    )
    db_session.add(teacher)
    await db_session.commit()
    await db_session.refresh(teacher)
    return teacher


@pytest.fixture
async def active_admin(db_session: AsyncSession, seeded_inst: Institution) -> User:
    admin = User(
        email="admin_hier@uni.edu",
        full_name="Admin Bob",
        role=UserRole.ADMIN,
        is_active=True,
        institution_id=seeded_inst.id,
    )
    db_session.add(admin)
    await db_session.commit()
    await db_session.refresh(admin)
    return admin


# --- Hierarchy Creation Tests ---


async def test_create_department_success(
    db_session: AsyncSession, seeded_inst: Institution
) -> None:
    service = AcademicHierarchyService(db_session)
    dept = await service.create_department(seeded_inst.id, "EE", "Electrical Engineering")
    assert dept.id is not None
    assert dept.code == "EE"
    assert dept.active is True

    # Get department check
    repo = DepartmentRepository(db_session)
    fetched = await repo.get_by_id(dept.id)
    assert fetched is not None
    assert fetched.code == "EE"


async def test_create_department_duplicate_fails(
    db_session: AsyncSession, seeded_dept: Department
) -> None:
    service = AcademicHierarchyService(db_session)
    with pytest.raises(ConflictError):
        await service.create_department(
            seeded_dept.institution_id, "CS", "Computer Science Duplicate"
        )


async def test_create_department_inactive_institution_fails(
    db_session: AsyncSession, seeded_inst: Institution
) -> None:
    service = AcademicHierarchyService(db_session)
    seeded_inst.active = False
    await db_session.commit()

    with pytest.raises(AppError) as exc:
        await service.create_department(seeded_inst.id, "EE", "Electrical Engineering")
    assert "inactive" in str(exc.value)


async def test_create_semester_success(db_session: AsyncSession, seeded_dept: Department) -> None:
    service = AcademicHierarchyService(db_session)
    sem = await service.create_semester(
        seeded_dept.institution_id, seeded_dept.id, 2, "Spring 2026"
    )
    assert sem.id is not None
    assert sem.number == 2
    assert sem.title == "Spring 2026"


async def test_create_semester_mismatch_institution_fails(
    db_session: AsyncSession, seeded_dept: Department
) -> None:
    service = AcademicHierarchyService(db_session)
    with pytest.raises(AppError) as exc:
        await service.create_semester(uuid.uuid4(), seeded_dept.id, 2, "Spring 2026")
    assert "different institution" in str(exc.value)


async def test_create_subject_success(db_session: AsyncSession, seeded_sem: Semester) -> None:
    service = AcademicHierarchyService(db_session)
    sub = await service.create_subject(
        seeded_sem.institution_id,
        seeded_sem.department_id,
        seeded_sem.id,
        "CS-102",
        "Data Structures",
        4,
    )
    assert sub.id is not None
    assert sub.subject_code == "CS-102"
    assert sub.credits == 4


async def test_validate_hierarchy_success(
    db_session: AsyncSession,
    seeded_inst: Institution,
    seeded_dept: Department,
    seeded_sem: Semester,
    seeded_sub: Subject,
) -> None:
    service = AcademicHierarchyService(db_session)
    await service.validate_hierarchy(seeded_inst.id, seeded_dept.id, seeded_sem.id, seeded_sub.id)


async def test_validate_hierarchy_invalid_path_fails(
    db_session: AsyncSession,
    seeded_inst: Institution,
    seeded_sem: Semester,
    seeded_sub: Subject,
) -> None:
    service = AcademicHierarchyService(db_session)
    # Give wrong department id
    wrong_dept_id = uuid.uuid4()
    with pytest.raises(AppError) as exc:
        await service.validate_hierarchy(
            seeded_inst.id, wrong_dept_id, seeded_sem.id, seeded_sub.id
        )
    assert "hierarchy path" in str(exc.value)


# --- Teacher Assignment Tests ---


async def test_assign_teacher_success(
    db_session: AsyncSession,
    active_admin: User,
    active_teacher: User,
    seeded_sub: Subject,
) -> None:
    service = TeacherAssignmentService(db_session)
    now = datetime.now(UTC)
    assignment = await service.assign_teacher(
        actor_id=active_admin.id,
        teacher_id=active_teacher.id,
        subject_id=seeded_sub.id,
        effective_from=now,
        effective_to=now + timedelta(days=90),
    )
    assert assignment.id is not None
    assert assignment.teacher_id == active_teacher.id
    assert assignment.subject_id == seeded_sub.id
    assert assignment.active is True

    # Validate assignment history entry
    hist_repo = AssignmentHistoryRepository(db_session)
    history = await hist_repo.list_by_assignment(assignment.id)
    assert len(history) == 1
    assert history[0].action == "assignment"
    assert history[0].actor_id == active_admin.id


async def test_assign_teacher_duplicate_fails(
    db_session: AsyncSession,
    active_admin: User,
    active_teacher: User,
    seeded_sub: Subject,
) -> None:
    service = TeacherAssignmentService(db_session)
    now = datetime.now(UTC)
    await service.assign_teacher(
        actor_id=active_admin.id,
        teacher_id=active_teacher.id,
        subject_id=seeded_sub.id,
        effective_from=now,
    )
    await db_session.commit()

    with pytest.raises(AppError) as exc:
        await service.assign_teacher(
            actor_id=active_admin.id,
            teacher_id=active_teacher.id,
            subject_id=seeded_sub.id,
            effective_from=now,
        )
    assert "already assigned" in str(exc.value)


async def test_assign_teacher_cross_institution_fails(
    db_session: AsyncSession,
    active_admin: User,
    active_teacher: User,
    seeded_sub: Subject,
) -> None:
    service = TeacherAssignmentService(db_session)

    # Change teacher's institution
    active_teacher.institution_id = uuid.uuid4()
    await db_session.commit()

    now = datetime.now(UTC)
    with pytest.raises(AppError) as exc:
        await service.assign_teacher(
            actor_id=active_admin.id,
            teacher_id=active_teacher.id,
            subject_id=seeded_sub.id,
            effective_from=now,
        )
    assert "different institution" in str(exc.value)


async def test_assign_teacher_inactive_teacher_fails(
    db_session: AsyncSession,
    active_admin: User,
    active_teacher: User,
    seeded_sub: Subject,
) -> None:
    service = TeacherAssignmentService(db_session)

    # Make teacher inactive
    active_teacher.is_active = False
    await db_session.commit()

    now = datetime.now(UTC)
    with pytest.raises(AppError) as exc:
        await service.assign_teacher(
            actor_id=active_admin.id,
            teacher_id=active_teacher.id,
            subject_id=seeded_sub.id,
            effective_from=now,
        )
    assert "inactive" in str(exc.value)


# --- Expiration, Removal, Reactivation Tests ---


async def test_remove_assignment(
    db_session: AsyncSession,
    active_admin: User,
    active_teacher: User,
    seeded_sub: Subject,
) -> None:
    service = TeacherAssignmentService(db_session)
    now = datetime.now(UTC)
    assignment = await service.assign_teacher(
        actor_id=active_admin.id,
        teacher_id=active_teacher.id,
        subject_id=seeded_sub.id,
        effective_from=now,
    )
    await db_session.commit()

    await service.remove_assignment(
        actor_id=active_admin.id, assignment_id=assignment.id, reason="Removed by admin"
    )
    await db_session.commit()

    repo = TeacherAssignmentRepository(db_session)
    fetched = await repo.get_by_id(assignment.id)
    assert fetched is not None
    assert fetched.active is False

    hist_repo = AssignmentHistoryRepository(db_session)
    history = await hist_repo.list_by_assignment(assignment.id)
    assert any(h.action == "removal" for h in history)


async def test_expire_assignment(
    db_session: AsyncSession,
    active_admin: User,
    active_teacher: User,
    seeded_sub: Subject,
) -> None:
    service = TeacherAssignmentService(db_session)
    now = datetime.now(UTC)
    assignment = await service.assign_teacher(
        actor_id=active_admin.id,
        teacher_id=active_teacher.id,
        subject_id=seeded_sub.id,
        effective_from=now,
    )
    await db_session.commit()

    await service.expire_assignment(
        actor_id=active_admin.id, assignment_id=assignment.id, reason="Course end"
    )
    await db_session.commit()

    repo = TeacherAssignmentRepository(db_session)
    fetched = await repo.get_by_id(assignment.id)
    assert fetched is not None
    assert fetched.active is False

    hist_repo = AssignmentHistoryRepository(db_session)
    history = await hist_repo.list_by_assignment(assignment.id)
    assert any(h.action == "expiration" for h in history)


async def test_reactivate_assignment(
    db_session: AsyncSession,
    active_admin: User,
    active_teacher: User,
    seeded_sub: Subject,
) -> None:
    service = TeacherAssignmentService(db_session)
    now = datetime.now(UTC)
    assignment = await service.assign_teacher(
        actor_id=active_admin.id,
        teacher_id=active_teacher.id,
        subject_id=seeded_sub.id,
        effective_from=now,
    )
    await db_session.commit()

    # Deactivate first
    await service.remove_assignment(
        actor_id=active_admin.id, assignment_id=assignment.id, reason="Temporary removal"
    )
    await db_session.commit()

    # Reactivate
    reactivated = await service.reactivate_assignment(
        actor_id=active_admin.id,
        assignment_id=assignment.id,
        effective_from=now + timedelta(days=5),
        reason="Restoring access",
    )
    await db_session.commit()

    assert reactivated.active is True
    assert reactivated.effective_from > now

    hist_repo = AssignmentHistoryRepository(db_session)
    history = await hist_repo.list_by_assignment(assignment.id)
    assert any(h.action == "reactivation" for h in history)


# --- Transfer Tests ---


async def test_transfer_subject(
    db_session: AsyncSession,
    active_admin: User,
    active_teacher: User,
    seeded_inst: Institution,
    seeded_sub: Subject,
) -> None:
    service = TeacherAssignmentService(db_session)
    now = datetime.now(UTC)

    # 1. Assign to teacher A
    assignment_a = await service.assign_teacher(
        actor_id=active_admin.id,
        teacher_id=active_teacher.id,
        subject_id=seeded_sub.id,
        effective_from=now,
    )
    await db_session.commit()

    # Create teacher B
    teacher_b = User(
        email="teacherB@uni.edu",
        full_name="Prof. Bob",
        role=UserRole.TEACHER,
        is_active=True,
        institution_id=seeded_inst.id,
    )
    db_session.add(teacher_b)
    await db_session.commit()
    await db_session.refresh(teacher_b)

    # 2. Transfer to teacher B
    transfer_time = now + timedelta(days=2)
    assignment_b = await service.transfer_subject(
        actor_id=active_admin.id,
        subject_id=seeded_sub.id,
        from_teacher_id=active_teacher.id,
        to_teacher_id=teacher_b.id,
        effective_from=transfer_time,
        reason="alice sick, bob taking over",
    )
    await db_session.commit()

    # 3. Verify teacher A's assignment is inactive
    assign_repo = TeacherAssignmentRepository(db_session)
    fetched_a = await assign_repo.get_by_id(assignment_a.id)
    assert fetched_a is not None
    assert fetched_a.active is False
    assert fetched_a.effective_to == transfer_time

    # 4. Verify teacher B's assignment is active
    fetched_b = await assign_repo.get_by_id(assignment_b.id)
    assert fetched_b is not None
    assert fetched_b.active is True
    assert fetched_b.teacher_id == teacher_b.id

    # 5. Check audit logs
    hist_repo = AssignmentHistoryRepository(db_session)
    history_old = await hist_repo.list_by_teacher(active_teacher.id)
    history_new = await hist_repo.list_by_teacher(teacher_b.id)

    assert any(h.action == "transfer" for h in history_old)
    assert any(h.action == "assignment" for h in history_new)


# --- IAM & Auth Provider Integration Tests ---


async def test_auth_provider_resolves_assigned_subjects(
    db_session: AsyncSession,
    active_teacher: User,
    active_admin: User,
    seeded_sub: Subject,
) -> None:
    # 1. Initially, principal has no subjects
    provider = ActorHeaderAuthProvider()
    principal = await provider.authenticate(db_session, actor_id=str(active_teacher.id))
    assert len(principal.assigned_subject_ids) == 0

    # 2. Assign teacher to a subject
    service = TeacherAssignmentService(db_session)
    now = datetime.now(UTC)
    await service.assign_teacher(
        actor_id=active_admin.id,
        teacher_id=active_teacher.id,
        subject_id=seeded_sub.id,
        effective_from=now,
    )
    await db_session.commit()

    # 3. Authenticate again, dynamic assignment loading should occur
    principal = await provider.authenticate(db_session, actor_id=str(active_teacher.id))
    assert seeded_sub.id in principal.assigned_subject_ids


async def test_policy_engine_uses_real_assignments(
    db_session: AsyncSession,
    active_teacher: User,
    active_admin: User,
    seeded_sub: Subject,
) -> None:
    from app.iam.permissions import Permission

    # 1. Authenticate teacher (initially has no subjects)
    provider = ActorHeaderAuthProvider()
    principal = await provider.authenticate(db_session, actor_id=str(active_teacher.id))

    engine = PolicyEngine()
    # Scoped permissions should fail
    assert not engine.has_permission(
        principal, Permission.DOCUMENT_UPLOAD, subject_id=seeded_sub.id
    )

    # 2. Assign teacher to subject
    service = TeacherAssignmentService(db_session)
    now = datetime.now(UTC)
    await service.assign_teacher(
        actor_id=active_admin.id,
        teacher_id=active_teacher.id,
        subject_id=seeded_sub.id,
        effective_from=now,
    )
    await db_session.commit()

    # 3. Re-authenticate teacher to load assigned subjects
    principal = await provider.authenticate(db_session, actor_id=str(active_teacher.id))

    # Scoped permissions should now pass for the assigned subject but not others
    assert engine.has_permission(principal, Permission.DOCUMENT_UPLOAD, subject_id=seeded_sub.id)
    assert not engine.has_permission(principal, Permission.DOCUMENT_UPLOAD, subject_id=uuid.uuid4())


# --- Additional Coverage Tests ---


async def test_repo_additional_methods(
    db_session: AsyncSession,
    seeded_inst: Institution,
    active_teacher: User,
    seeded_sub: Subject,
) -> None:
    # 1. InstitutionRepository get_by_code
    inst_repo = InstitutionRepository(db_session)
    fetched_inst = await inst_repo.get_by_code("UNI-001")
    assert fetched_inst is not None
    assert fetched_inst.id == seeded_inst.id

    # 2. TeacherAssignmentRepository get_active_assignments_by_teacher
    assign_repo = TeacherAssignmentRepository(db_session)
    assignments = await assign_repo.get_active_assignments_by_teacher(active_teacher.id)
    assert len(assignments) == 0

    # 3. AssignmentHistoryRepository list_by_subject and list_by_teacher
    hist_repo = AssignmentHistoryRepository(db_session)
    list1 = await hist_repo.list_by_subject(seeded_sub.id)
    list2 = await hist_repo.list_by_teacher(active_teacher.id)
    assert len(list1) == 0
    assert len(list2) == 0


async def test_create_department_errors(db_session: AsyncSession) -> None:
    service = AcademicHierarchyService(db_session)
    # Invalid institution
    with pytest.raises(NotFoundError):
        await service.create_department(uuid.uuid4(), "EE", "EE")


async def test_create_semester_errors(db_session: AsyncSession, seeded_dept: Department) -> None:
    service = AcademicHierarchyService(db_session)
    # Invalid department
    with pytest.raises(NotFoundError):
        await service.create_semester(seeded_dept.institution_id, uuid.uuid4(), 2, "Spring")

    # Inactive department
    seeded_dept.active = False
    await db_session.commit()
    with pytest.raises(AppError) as exc:
        await service.create_semester(seeded_dept.institution_id, seeded_dept.id, 2, "Spring")
    assert "deleted/inactive" in str(exc.value)


async def test_create_subject_errors(db_session: AsyncSession, seeded_sem: Semester) -> None:
    service = AcademicHierarchyService(db_session)
    # Invalid semester
    with pytest.raises(NotFoundError):
        await service.create_subject(
            seeded_sem.institution_id,
            seeded_sem.department_id,
            uuid.uuid4(),
            "CS-200",
            "Adv CS",
            4,
        )

    # Inactive semester
    seeded_sem.active = False
    await db_session.commit()
    with pytest.raises(AppError) as exc:
        await service.create_subject(
            seeded_sem.institution_id,
            seeded_sem.department_id,
            seeded_sem.id,
            "CS-200",
            "Adv CS",
            4,
        )
    assert "expired/inactive" in str(exc.value)


async def test_validate_hierarchy_errors(
    db_session: AsyncSession,
    seeded_inst: Institution,
    seeded_dept: Department,
    seeded_sem: Semester,
    seeded_sub: Subject,
) -> None:
    service = AcademicHierarchyService(db_session)

    # Inactive semester
    seeded_sem.active = False
    await db_session.commit()
    with pytest.raises(AppError) as exc:
        await service.validate_hierarchy(
            seeded_inst.id, seeded_dept.id, seeded_sem.id, seeded_sub.id
        )
    assert "Semester is inactive" in str(exc.value)
    seeded_sem.active = True
    await db_session.commit()

    # Inactive department
    seeded_dept.active = False
    await db_session.commit()
    with pytest.raises(AppError) as exc:
        await service.validate_hierarchy(
            seeded_inst.id, seeded_dept.id, seeded_sem.id, seeded_sub.id
        )
    assert "Department is deleted" in str(exc.value)
    seeded_dept.active = True
    await db_session.commit()

    # Inactive institution
    seeded_inst.active = False
    await db_session.commit()
    with pytest.raises(AppError) as exc:
        await service.validate_hierarchy(
            seeded_inst.id, seeded_dept.id, seeded_sem.id, seeded_sub.id
        )
    assert "Institution is inactive" in str(exc.value)


async def test_assign_teacher_errors(
    db_session: AsyncSession,
    active_admin: User,
    active_teacher: User,
    seeded_sub: Subject,
) -> None:
    service = TeacherAssignmentService(db_session)
    now = datetime.now(UTC)

    # Invalid subject
    with pytest.raises(NotFoundError):
        await service.assign_teacher(active_admin.id, active_teacher.id, uuid.uuid4(), now)

    # Inactive subject
    seeded_sub.active = False
    await db_session.commit()
    with pytest.raises(AppError) as exc:
        await service.assign_teacher(active_admin.id, active_teacher.id, seeded_sub.id, now)
    assert "Subject is inactive" in str(exc.value)
    seeded_sub.active = True
    await db_session.commit()

    # Invalid teacher
    with pytest.raises(NotFoundError):
        await service.assign_teacher(active_admin.id, uuid.uuid4(), seeded_sub.id, now)

    # Inactive teacher
    active_teacher.is_active = False
    await db_session.commit()
    with pytest.raises(AppError) as exc:
        await service.assign_teacher(active_admin.id, active_teacher.id, seeded_sub.id, now)
    assert "Teacher is inactive" in str(exc.value)
    active_teacher.is_active = True
    await db_session.commit()

    # Invalid role
    active_teacher.role = UserRole.STUDENT
    await db_session.commit()
    with pytest.raises(AppError) as exc:
        await service.assign_teacher(active_admin.id, active_teacher.id, seeded_sub.id, now)
    assert "teacher role" in str(exc.value)


async def test_remove_assignment_errors(
    db_session: AsyncSession, active_admin: User, active_teacher: User, seeded_sub: Subject
) -> None:
    service = TeacherAssignmentService(db_session)
    with pytest.raises(NotFoundError):
        await service.remove_assignment(active_admin.id, uuid.uuid4(), "test")

    # Double remove
    assignment = await service.assign_teacher(
        active_admin.id, active_teacher.id, seeded_sub.id, datetime.now(UTC)
    )
    await db_session.commit()

    await service.remove_assignment(active_admin.id, assignment.id, "remove")
    await db_session.commit()

    with pytest.raises(AppError) as exc:
        await service.remove_assignment(active_admin.id, assignment.id, "remove again")
    assert "already inactive" in str(exc.value)


async def test_transfer_subject_errors(
    db_session: AsyncSession,
    active_admin: User,
    active_teacher: User,
    seeded_sub: Subject,
) -> None:
    service = TeacherAssignmentService(db_session)
    # Mismatch / active assignment not found for old teacher
    with pytest.raises(NotFoundError):
        await service.transfer_subject(
            active_admin.id, seeded_sub.id, active_teacher.id, uuid.uuid4(), datetime.now(UTC)
        )


async def test_expire_assignment_errors(db_session: AsyncSession, active_admin: User) -> None:
    service = TeacherAssignmentService(db_session)
    with pytest.raises(NotFoundError):
        await service.expire_assignment(active_admin.id, uuid.uuid4(), "test")


async def test_reactivate_assignment_errors(
    db_session: AsyncSession,
    active_admin: User,
    active_teacher: User,
    seeded_sub: Subject,
) -> None:
    service = TeacherAssignmentService(db_session)
    now = datetime.now(UTC)
    assignment = await service.assign_teacher(
        actor_id=active_admin.id,
        teacher_id=active_teacher.id,
        subject_id=seeded_sub.id,
        effective_from=now,
    )
    await db_session.commit()

    # Already active reactivate should fail
    with pytest.raises(AppError) as exc:
        await service.reactivate_assignment(active_admin.id, assignment.id, now)
    assert "already active" in str(exc.value)

    # Deactivate it
    await service.remove_assignment(active_admin.id, assignment.id, "reason")
    await db_session.commit()

    # Inactive subject reactivate should fail
    seeded_sub.active = False
    await db_session.commit()
    with pytest.raises(AppError) as exc:
        await service.reactivate_assignment(active_admin.id, assignment.id, now)
    assert "Subject is inactive" in str(exc.value)
    seeded_sub.active = True
    await db_session.commit()

    # Inactive teacher reactivate should fail
    active_teacher.is_active = False
    await db_session.commit()
    with pytest.raises(AppError) as exc:
        await service.reactivate_assignment(active_admin.id, assignment.id, now)
    assert "Teacher is inactive" in str(exc.value)
    active_teacher.is_active = True
    await db_session.commit()

    # Invalid assignment reactivate should 404
    with pytest.raises(NotFoundError):
        await service.reactivate_assignment(active_admin.id, uuid.uuid4(), now)

