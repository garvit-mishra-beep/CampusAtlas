import uuid
import pytest
from datetime import datetime, timedelta, UTC
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.enums import UserRole, SourceType, AuditAction, AuditTargetType, LifecycleStatus
from app.models.user import User
from app.models.academic import TeacherAssignment
from app.models.document import Document
from app.models.document_version import DocumentVersion
from app.models.audit_log import AuditLog
from app.services.academic import AcademicHierarchyService, TeacherAssignmentService
from tests.conftest import auth_headers, pdf_upload_file, fake_pdf_bytes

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
    sub = await hier.create_subject(inst.id, dept.id, sem.id, subject_code="CS-101", subject_name="Intro to CS", credits=4)
    sub2 = await hier.create_subject(inst.id, dept.id, sem.id, subject_code="CS-102", subject_name="Data Structures", credits=4)
    
    # 5. Seed Users
    # Student
    student = User(email="student@ti.edu", full_name="Student Sam", role=UserRole.STUDENT, is_active=True, institution_id=inst.id)
    # Teacher 1 (assigned to CS-101)
    teacher1 = User(email="teacher1@ti.edu", full_name="Teacher Ted", role=UserRole.TEACHER, is_active=True, institution_id=inst.id)
    # Teacher 2 (no assignments)
    teacher2 = User(email="teacher2@ti.edu", full_name="Teacher Tina", role=UserRole.TEACHER, is_active=True, institution_id=inst.id)
    # Admin
    admin = User(email="admin@ti.edu", full_name="Admin Amy", role=UserRole.ADMIN, is_active=True, institution_id=inst.id)
    # Super Admin
    super_admin = User(email="super@campus.edu", full_name="Super Sally", role=UserRole.SUPER_ADMIN, is_active=True, institution_id=inst.id)

    db_session.add_all([student, teacher1, teacher2, admin, super_admin])
    await db_session.commit()
    
    # 6. Assign Teacher 1 to CS-101
    assign_service = TeacherAssignmentService(db_session)
    now = datetime.now(UTC)
    assignment = await assign_service.assign_teacher(
        actor_id=admin.id,
        teacher_id=teacher1.id,
        subject_id=sub.id,
        effective_from=now,
        effective_to=now + timedelta(days=90),
    )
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
        "assignment": assignment,
    }


async def test_upload_authorization_flow(api_client: AsyncClient, db_session: AsyncSession, seeded_hierarchy: dict):
    h = seeded_hierarchy
    
    # --- 1. STUDENT CANNOT UPLOAD ---
    files = pdf_upload_file(unique=str(uuid.uuid4()))
    resp = await api_client.post(
        "/api/v1/documents/upload",
        headers=auth_headers(h["student"]),
        files=files,
        data={
            "title": "Student Syllabus",
            "source_type": SourceType.POLICY.value,
            "priority_tier": 3,
            "institution_id": str(h["inst"].id),
            "department_id": str(h["dept"].id),
            "semester_id": str(h["sem"].id),
            "subject_id": str(h["sub"].id),
            "effective_date": datetime.now(UTC).isoformat(),
        }
    )
    assert resp.status_code == 403
    
    # Check that an UPLOAD_UNAUTHORIZED audit log was recorded for the student attempt
    stmt = select(AuditLog).where(AuditLog.action == AuditAction.UPLOAD_UNAUTHORIZED).order_by(AuditLog.created_at.desc())
    audit_res = await db_session.scalars(stmt)
    student_audit = audit_res.first()
    assert student_audit is not None
    assert student_audit.actor_id == h["student"].id
    assert student_audit.event_metadata["reason"] == "unauthorized_upload"

    # --- 2. TEACHER WITH ASSIGNMENT CAN UPLOAD TO ASSIGNED SUBJECT ---
    files = pdf_upload_file(unique=str(uuid.uuid4()))
    resp = await api_client.post(
        "/api/v1/documents/upload",
        headers=auth_headers(h["teacher1"]),
        files=files,
        data={
            "title": "Intro to CS Syllabus",
            "source_type": SourceType.POLICY.value,
            "priority_tier": 3,
            "institution_id": str(h["inst"].id),
            "department_id": str(h["dept"].id),
            "semester_id": str(h["sem"].id),
            "subject_id": str(h["sub"].id),
            "effective_date": datetime.now(UTC).isoformat(),
        }
    )
    assert resp.status_code == 201
    upload_data = resp.json()
    doc_id = uuid.UUID(upload_data["document_id"])
    ver_id = uuid.UUID(upload_data["id"])
    
    # Verify Document table ownership columns are populated and correct
    stmt_doc = select(Document).where(Document.id == doc_id)
    doc_row = (await db_session.scalars(stmt_doc)).one()
    assert doc_row.institution_id == h["inst"].id
    assert doc_row.department_id == h["dept"].id
    assert doc_row.semester_id == h["sem"].id
    assert doc_row.subject_id == h["sub"].id
    assert doc_row.uploaded_by == h["teacher1"].id
    assert doc_row.uploaded_by_role == UserRole.TEACHER.value
    assert doc_row.teacher_assignment_id == h["assignment"].id

    # Verify DOCUMENT_CREATED audit log exists
    stmt_audit = select(AuditLog).where(AuditLog.action == AuditAction.DOCUMENT_CREATED).order_by(AuditLog.created_at.desc())
    doc_created_audit = (await db_session.scalars(stmt_audit)).first()
    assert doc_created_audit is not None
    assert doc_created_audit.actor_id == h["teacher1"].id
    assert doc_created_audit.target_id == doc_id

    # --- 3. TEACHER CANNOT UPLOAD TO UNASSIGNED SUBJECT ---
    files = pdf_upload_file(unique=str(uuid.uuid4()))
    resp = await api_client.post(
        "/api/v1/documents/upload",
        headers=auth_headers(h["teacher1"]),
        files=files,
        data={
            "title": "Data Structures Syllabus",
            "source_type": SourceType.POLICY.value,
            "priority_tier": 3,
            "institution_id": str(h["inst"].id),
            "department_id": str(h["dept"].id),
            "semester_id": str(h["sem"].id),
            "subject_id": str(h["sub2"].id),
            "effective_date": datetime.now(UTC).isoformat(),
        }
    )
    assert resp.status_code == 403
    
    # Verify UPLOAD_UNAUTHORIZED audit log exists
    stmt_audit_unauth = select(AuditLog).where(
        AuditLog.action == AuditAction.UPLOAD_UNAUTHORIZED,
        AuditLog.actor_id == h["teacher1"].id
    ).order_by(AuditLog.created_at.desc())
    unauth_audit = (await db_session.scalars(stmt_audit_unauth)).first()
    assert unauth_audit is not None
    assert unauth_audit.event_metadata["reason"] == "unauthorized_upload"

    # --- 3B. ADMIN UPLOADS WITH MISMATCHED HIERARCHY (VALIDATION FAILURE) ---
    files = pdf_upload_file(unique=str(uuid.uuid4()))
    resp = await api_client.post(
        "/api/v1/documents/upload",
        headers=auth_headers(h["admin"]),
        files=files,
        data={
            "title": "Mismatched Admin Catalog",
            "source_type": SourceType.REGULATION.value,
            "priority_tier": 1,
            "institution_id": str(h["inst"].id),
            "department_id": str(h["dept"].id),
            "semester_id": str(h["sem"].id),
            "subject_id": str(uuid.uuid4()),  # Random subject ID
            "effective_date": datetime.now(UTC).isoformat(),
        }
    )
    assert resp.status_code == 404  # validate_hierarchy raises NotFoundError for unknown subject
    
    # Verify VALIDATION_FAILED audit log exists
    stmt_audit_vf = select(AuditLog).where(
        AuditLog.action == AuditAction.VALIDATION_FAILED,
        AuditLog.actor_id == h["admin"].id
    ).order_by(AuditLog.created_at.desc())
    vf_audit = (await db_session.scalars(stmt_audit_vf)).first()
    assert vf_audit is not None
    assert vf_audit.event_metadata["reason"] == "hierarchy_validation_failure"

    # --- 4. ADMIN CAN UPLOAD INSTITUTION-WIDE WITHOUT SUBJECT ASSIGNMENT ---
    files = pdf_upload_file(unique=str(uuid.uuid4()))
    resp = await api_client.post(
        "/api/v1/documents/upload",
        headers=auth_headers(h["admin"]),
        files=files,
        data={
            "title": "Admin Catalog",
            "source_type": SourceType.REGULATION.value,
            "priority_tier": 1,
            "institution_id": str(h["inst"].id),
            "department_id": str(h["dept"].id),
            "semester_id": str(h["sem"].id),
            "subject_id": str(h["sub2"].id),
            "effective_date": datetime.now(UTC).isoformat(),
        }
    )
    assert resp.status_code == 201
    admin_doc_id = uuid.UUID(resp.json()["document_id"])
    stmt_admin_doc = select(Document).where(Document.id == admin_doc_id)
    admin_doc_row = (await db_session.scalars(stmt_admin_doc)).one()
    assert admin_doc_row.uploaded_by == h["admin"].id
    assert admin_doc_row.uploaded_by_role == UserRole.ADMIN.value
    assert admin_doc_row.teacher_assignment_id is None


async def test_version_replacement_and_ownership_inheritance(api_client: AsyncClient, db_session: AsyncSession, seeded_hierarchy: dict):
    h = seeded_hierarchy

    # 1. Teacher 1 uploads a document to CS-101
    files = pdf_upload_file(unique=str(uuid.uuid4()))
    resp = await api_client.post(
        "/api/v1/documents/upload",
        headers=auth_headers(h["teacher1"]),
        files=files,
        data={
            "title": "Teacher Document",
            "source_type": SourceType.POLICY.value,
            "priority_tier": 3,
            "institution_id": str(h["inst"].id),
            "department_id": str(h["dept"].id),
            "semester_id": str(h["sem"].id),
            "subject_id": str(h["sub"].id),
            "effective_date": datetime.now(UTC).isoformat(),
        }
    )
    assert resp.status_code == 201
    doc_id = uuid.UUID(resp.json()["document_id"])
    draft_ver1_id = uuid.UUID(resp.json()["id"])
    
    # Publish version 1 to make it ACTIVE so it can be replaced
    resp_pub = await api_client.post(
        f"/api/v1/documents/{doc_id}/versions/{draft_ver1_id}/publish",
        headers=auth_headers(h["admin"])
    )
    assert resp_pub.status_code == 200

    # 2. Teacher 1 (owner) uploads a new version (draft version 2)
    files2 = pdf_upload_file(unique=str(uuid.uuid4()))
    resp_v2 = await api_client.post(
        f"/api/v1/documents/{doc_id}/upload",
        headers=auth_headers(h["teacher1"]),
        files=files2,
        data={
            "effective_date": datetime.now(UTC).isoformat(),
        }
    )
    assert resp_v2.status_code == 201
    draft_ver2_id = uuid.UUID(resp_v2.json()["id"])

    # Verify version 2 inherits original document uploader and ownership
    stmt_v2 = select(DocumentVersion).where(DocumentVersion.id == draft_ver2_id)
    v2_row = (await db_session.scalars(stmt_v2)).one()
    assert v2_row.uploaded_by == h["teacher1"].id  # Inherits uploader

    # 3. Teacher 2 (not owner) tries to upload a new version on Teacher 1's document
    files_t2 = pdf_upload_file(unique=str(uuid.uuid4()))
    resp_t2 = await api_client.post(
        f"/api/v1/documents/{doc_id}/upload",
        headers=auth_headers(h["teacher2"]),
        files=files_t2,
        data={
            "effective_date": datetime.now(UTC).isoformat(),
        }
    )
    assert resp_t2.status_code == 403
    
    # Check that UPLOAD_UNAUTHORIZED audit log exists for Teacher 2 version upload attempt
    stmt_audit = select(AuditLog).where(
        AuditLog.action == AuditAction.UPLOAD_UNAUTHORIZED,
        AuditLog.actor_id == h["teacher2"].id
    ).order_by(AuditLog.created_at.desc())
    audit_row = (await db_session.scalars(stmt_audit)).first()
    assert audit_row is not None
    assert audit_row.event_metadata["reason"] == "unauthorized_replacement"

    # 4. Teacher 1 replaces the active version with version 2
    resp_repl = await api_client.post(
        f"/api/v1/documents/{doc_id}/versions/{draft_ver2_id}/replace",
        headers=auth_headers(h["teacher1"])
    )
    assert resp_repl.status_code == 200

    # 5. Teacher 2 (not owner) tries to replace version 1 with a new version (should be rejected)
    # Let's upload another draft version as Teacher 1 first
    files3 = pdf_upload_file(unique=str(uuid.uuid4()))
    resp_v3 = await api_client.post(
        f"/api/v1/documents/{doc_id}/upload",
        headers=auth_headers(h["teacher1"]),
        files=files3,
        data={
            "effective_date": datetime.now(UTC).isoformat(),
        }
    )
    draft_ver3_id = uuid.UUID(resp_v3.json()["id"])
    
    resp_repl_fail = await api_client.post(
        f"/api/v1/documents/{doc_id}/versions/{draft_ver3_id}/replace",
        headers=auth_headers(h["teacher2"])
    )
    assert resp_repl_fail.status_code == 403


async def test_draft_deletion_ownership(api_client: AsyncClient, db_session: AsyncSession, seeded_hierarchy: dict):
    h = seeded_hierarchy

    # 1. Teacher 1 uploads a document
    files = pdf_upload_file(unique=str(uuid.uuid4()))
    resp = await api_client.post(
        "/api/v1/documents/upload",
        headers=auth_headers(h["teacher1"]),
        files=files,
        data={
            "title": "Deletable Doc",
            "source_type": SourceType.POLICY.value,
            "priority_tier": 3,
            "institution_id": str(h["inst"].id),
            "department_id": str(h["dept"].id),
            "semester_id": str(h["sem"].id),
            "subject_id": str(h["sub"].id),
            "effective_date": datetime.now(UTC).isoformat(),
        }
    )
    assert resp.status_code == 201
    doc_id = uuid.UUID(resp.json()["document_id"])
    ver_id = uuid.UUID(resp.json()["id"])

    # 2. Teacher 2 (not owner) tries to delete the draft
    resp_del_fail = await api_client.delete(
        f"/api/v1/uploads/{ver_id}",
        headers=auth_headers(h["teacher2"])
    )
    assert resp_del_fail.status_code == 403

    # Check unauthorized delete audit log
    stmt_audit = select(AuditLog).where(
        AuditLog.action == AuditAction.UPLOAD_UNAUTHORIZED,
        AuditLog.actor_id == h["teacher2"].id
    ).order_by(AuditLog.created_at.desc())
    audit_row = (await db_session.scalars(stmt_audit)).first()
    assert audit_row is not None
    assert audit_row.event_metadata["reason"] == "unauthorized_deletion"

    # 3. Teacher 1 (owner) deletes the draft
    resp_del_success = await api_client.delete(
        f"/api/v1/uploads/{ver_id}",
        headers=auth_headers(h["teacher1"])
    )
    assert resp_del_success.status_code == 204

    # Verify version is deleted from DB
    stmt_ver = select(DocumentVersion).where(DocumentVersion.id == ver_id)
    assert (await db_session.scalars(stmt_ver)).first() is None


async def test_anonymous_upload_rejected_and_audited(api_client: AsyncClient, db_session: AsyncSession, seeded_hierarchy: dict):
    h = seeded_hierarchy
    
    # Send request without X-Actor-Id header
    files = pdf_upload_file(unique=str(uuid.uuid4()))
    resp = await api_client.post(
        "/api/v1/documents/upload",
        files=files,
        data={
            "title": "Anonymous Doc",
            "source_type": SourceType.POLICY.value,
            "priority_tier": 3,
            "institution_id": str(h["inst"].id),
            "department_id": str(h["dept"].id),
            "semester_id": str(h["sem"].id),
            "subject_id": str(h["sub"].id),
            "effective_date": datetime.now(UTC).isoformat(),
        }
    )
    assert resp.status_code == 401
    
    # Verify that UPLOAD_UNAUTHORIZED audit log exists with actor_id as NULL
    stmt_audit = select(AuditLog).where(
        AuditLog.action == AuditAction.UPLOAD_UNAUTHORIZED,
        AuditLog.actor_id == None
    ).order_by(AuditLog.created_at.desc())
    audit_row = (await db_session.scalars(stmt_audit)).first()
    assert audit_row is not None
    assert audit_row.event_metadata["reason"] == "authentication_failed"
