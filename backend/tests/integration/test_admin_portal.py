import uuid

import pytest
from app.models.academic import TeacherAssignment
from app.models.audit_log import AuditLog
from app.models.enums import AuditAction, UserRole
from app.models.user import User
from app.services.academic import AcademicHierarchyService
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from tests.conftest import auth_headers

pytestmark = pytest.mark.asyncio


@pytest.fixture
async def seeded_hierarchy(db_session: AsyncSession):
    # 1. Seed Institution
    hier = AcademicHierarchyService(db_session)
    inst = await hier.create_institution(code="INST-1", name="Test Institution", short_name="TI")

    # 2. Seed Department
    dept = await hier.create_department(inst.id, code="CS", name="Computer Science")

    # 3. Seed Semester
    sem = await hier.create_semester(inst.id, dept.id, number=1, title="Fall 2026")

    # 4. Seed Subjects
    sub = await hier.create_subject(
        inst.id, dept.id, sem.id, subject_code="CS-101", subject_name="Intro to CS", credits=4
    )
    sub2 = await hier.create_subject(
        inst.id, dept.id, sem.id, subject_code="CS-102", subject_name="Data Structures", credits=4
    )

    # 5. Seed Users
    student = User(
        email="student@ti.edu",
        full_name="Student Sam",
        role=UserRole.STUDENT,
        is_active=True,
        institution_id=inst.id,
    )
    teacher1 = User(
        email="teacher1@ti.edu",
        full_name="Teacher Ted",
        role=UserRole.TEACHER,
        is_active=True,
        institution_id=inst.id,
    )
    teacher2 = User(
        email="teacher2@ti.edu",
        full_name="Teacher Tina",
        role=UserRole.TEACHER,
        is_active=True,
        institution_id=inst.id,
    )
    admin = User(
        email="admin@ti.edu",
        full_name="Admin Amy",
        role=UserRole.ADMIN,
        is_active=True,
        institution_id=inst.id,
    )
    super_admin = User(
        email="super@campus.edu",
        full_name="Super Sally",
        role=UserRole.SUPER_ADMIN,
        is_active=True,
        institution_id=inst.id,
    )

    db_session.add_all([student, teacher1, teacher2, admin, super_admin])
    await db_session.commit()

    return {
        "inst": inst,
        "dept": dept,
        "sem": sem,
        "sub": sub,
        "sub2": sub2,
        "student": student,
        "teacher1": teacher1,
        "teacher2": teacher2,
        "admin": admin,
        "super_admin": super_admin,
    }


async def test_create_teacher_flow(
    api_client: AsyncClient, db_session: AsyncSession, seeded_hierarchy: dict
):
    h = seeded_hierarchy

    # 1. Admin creates a new teacher
    resp = await api_client.post(
        "/api/v1/admin/teachers",
        headers=auth_headers(h["admin"]),
        json={"email": "teacher3@ti.edu", "full_name": "Teacher Tom", "is_active": True},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["email"] == "teacher3@ti.edu"
    assert data["role"] == UserRole.TEACHER.value

    # Verify audit log USER_CREATED is written
    stmt = select(AuditLog).where(
        AuditLog.action == AuditAction.USER_CREATED, AuditLog.target_id == uuid.UUID(data["id"])
    )
    audit_row = (await db_session.scalars(stmt)).first()
    assert audit_row is not None
    assert audit_row.actor_id == h["admin"].id

    # 2. Prevent duplicate email creation
    resp_dup = await api_client.post(
        "/api/v1/admin/teachers",
        headers=auth_headers(h["admin"]),
        json={"email": "teacher3@ti.edu", "full_name": "Teacher Tom Duplicate", "is_active": True},
    )
    assert resp_dup.status_code == 409

    # 3. Student is forbidden from creating teacher
    resp_stud = await api_client.post(
        "/api/v1/admin/teachers",
        headers=auth_headers(h["student"]),
        json={"email": "teacher4@ti.edu", "full_name": "Teacher Tracy", "is_active": True},
    )
    assert resp_stud.status_code == 403


async def test_teacher_subject_assignment_workflow(
    api_client: AsyncClient, db_session: AsyncSession, seeded_hierarchy: dict
):
    h = seeded_hierarchy

    # 1. Admin assigns Teacher 1 to CS-101
    resp_assign = await api_client.post(
        "/api/v1/admin/teachers/assignments",
        headers=auth_headers(h["admin"]),
        json={
            "teacher_id": str(h["teacher1"].id),
            "subject_id": str(h["sub"].id),
            "reason": "Assigning CS-101 syllabus",
        },
    )
    assert resp_assign.status_code == 200
    assign_id = uuid.UUID(resp_assign.json()["id"])

    # 2. Deactivate/Remove assignment
    resp_remove = await api_client.post(
        f"/api/v1/admin/teachers/assignments/{assign_id}/remove",
        headers=auth_headers(h["admin"]),
        json={"reason": "Replacing teacher"},
    )
    assert resp_remove.status_code == 200

    # Verify assignment active state is false
    stmt = select(TeacherAssignment).where(TeacherAssignment.id == assign_id)
    ta_row = (await db_session.scalars(stmt)).one()
    assert ta_row.active is False

    # 3. Assign Teacher 1 to CS-101 again (so we can test transfer)
    resp_assign2 = await api_client.post(
        "/api/v1/admin/teachers/assignments",
        headers=auth_headers(h["admin"]),
        json={
            "teacher_id": str(h["teacher1"].id),
            "subject_id": str(h["sub"].id),
            "reason": "Assigning CS-101 again",
        },
    )
    assert resp_assign2.status_code == 200

    # 4. Transfer CS-101 assignment from Teacher 1 to Teacher 2
    resp_transfer = await api_client.post(
        "/api/v1/admin/teachers/assignments/transfer",
        headers=auth_headers(h["admin"]),
        json={
            "subject_id": str(h["sub"].id),
            "from_teacher_id": str(h["teacher1"].id),
            "to_teacher_id": str(h["teacher2"].id),
            "reason": "Transferring CS-101",
        },
    )
    assert resp_transfer.status_code == 200
    new_assign_id = uuid.UUID(resp_transfer.json()["id"])

    # Verify Teacher 1 CS-101 assignment is now inactive, and Teacher 2 is active
    stmt_t1 = select(TeacherAssignment).where(
        TeacherAssignment.teacher_id == h["teacher1"].id,
        TeacherAssignment.subject_id == h["sub"].id,
    )
    t1_assigns = (await db_session.scalars(stmt_t1)).all()
    # All Teacher 1 assignments should be inactive now
    assert all(not a.active for a in t1_assigns)

    stmt_t2 = select(TeacherAssignment).where(TeacherAssignment.id == new_assign_id)
    t2_ta = (await db_session.scalars(stmt_t2)).one()
    assert t2_ta.active is True


async def test_user_role_management_boundaries(
    api_client: AsyncClient, db_session: AsyncSession, seeded_hierarchy: dict
):
    h = seeded_hierarchy

    # 1. Admin creates a user in their institution
    resp_create = await api_client.post(
        "/api/v1/admin/users",
        headers=auth_headers(h["admin"]),
        json={
            "email": "user_stud@ti.edu",
            "full_name": "Student Bob",
            "role": UserRole.STUDENT.value,
            "is_active": True,
        },
    )
    assert resp_create.status_code == 200
    target_user_id = uuid.UUID(resp_create.json()["id"])

    # 2. Admin cannot create SUPER_ADMIN user
    resp_super = await api_client.post(
        "/api/v1/admin/users",
        headers=auth_headers(h["admin"]),
        json={
            "email": "user_sa@ti.edu",
            "full_name": "Super Bob",
            "role": UserRole.SUPER_ADMIN.value,
            "is_active": True,
        },
    )
    assert resp_super.status_code == 403

    # 3. Super Admin CAN create SUPER_ADMIN user
    resp_sa_create = await api_client.post(
        "/api/v1/admin/users",
        headers=auth_headers(h["super_admin"]),
        json={
            "email": "user_sa_real@ti.edu",
            "full_name": "Super Sally Real",
            "role": UserRole.SUPER_ADMIN.value,
            "is_active": True,
        },
    )
    assert resp_sa_create.status_code == 200

    # 4. Admin updates user role to TEACHER
    resp_role = await api_client.post(
        f"/api/v1/admin/users/{target_user_id}/role",
        headers=auth_headers(h["admin"]),
        json={"role": UserRole.TEACHER.value},
    )
    assert resp_role.status_code == 200
    assert resp_role.json()["role"] == UserRole.TEACHER.value

    # 5. Admin suspends user
    resp_susp = await api_client.post(
        f"/api/v1/admin/users/{target_user_id}/suspend",
        headers=auth_headers(h["admin"]),
        json={"suspend": True},
    )
    assert resp_susp.status_code == 200
    assert resp_susp.json()["is_active"] is False

    # 6. Admin deletes user
    resp_del = await api_client.delete(
        f"/api/v1/admin/users/{target_user_id}", headers=auth_headers(h["admin"])
    )
    assert resp_del.status_code == 200

    # Verify user deleted from database
    stmt = select(User).where(User.id == target_user_id)
    assert (await db_session.scalars(stmt)).first() is None


async def test_admin_dashboards(
    api_client: AsyncClient, db_session: AsyncSession, seeded_hierarchy: dict
):
    h = seeded_hierarchy

    # Assign Teacher 1 to CS-101 first
    resp_assign = await api_client.post(
        "/api/v1/admin/teachers/assignments",
        headers=auth_headers(h["admin"]),
        json={
            "teacher_id": str(h["teacher1"].id),
            "subject_id": str(h["sub"].id),
            "reason": "Assigning for dashboard validation",
        },
    )
    assert resp_assign.status_code == 200

    # 1. Overview Dashboard
    resp_overview = await api_client.get(
        "/api/v1/admin/dashboards/overview", headers=auth_headers(h["admin"])
    )
    assert resp_overview.status_code == 200
    data_overview = resp_overview.json()
    assert data_overview["total_teachers"] == 2
    assert data_overview["active_assignments"] == 1
    assert data_overview["total_subjects"] == 2
    assert data_overview["total_departments"] == 1

    # 2. Teachers Dashboard
    resp_teachers = await api_client.get(
        "/api/v1/admin/dashboards/teachers", headers=auth_headers(h["admin"])
    )
    assert resp_teachers.status_code == 200
    data_teachers = resp_teachers.json()
    assert len(data_teachers) == 2
    # Teacher 1 should have active assignment
    t1_data = next(x for x in data_teachers if x["id"] == str(h["teacher1"].id))
    assert t1_data["active_assignments_count"] == 1
    assert t1_data["assignments"][0]["subject_code"] == "CS-101"

    # 3. Subjects Dashboard
    resp_subjects = await api_client.get(
        "/api/v1/admin/dashboards/subjects", headers=auth_headers(h["admin"])
    )
    assert resp_subjects.status_code == 200
    data_subjects = resp_subjects.json()
    assert len(data_subjects) == 2
    cs101_data = next(x for x in data_subjects if x["subject_code"] == "CS-101")
    assert cs101_data["active_assignments_count"] == 1
    assert cs101_data["teachers"][0]["teacher_email"] == "teacher1@ti.edu"
