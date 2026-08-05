import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppError, ConflictError, NotFoundError
from app.iam.principal import Principal
from app.models.academic import Department, Semester, Subject, TeacherAssignment
from app.models.enums import AuditAction, AuditTargetType, UserRole
from app.models.user import User
from app.repositories.audit import AuditRepository
from app.repositories.user import UserRepository


class AdminPortalService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._user_repo = UserRepository(session)
        self._audit_repo = AuditRepository(session)

    # --- User / Role Management ---

    async def create_user(
        self,
        actor: Principal,
        email: str,
        full_name: str,
        role: UserRole,
        is_active: bool = True,
    ) -> User:
        # Enforce boundary: Standard admin cannot create Super Admin
        if role == UserRole.SUPER_ADMIN and not actor.is_super_admin:
            raise AppError(
                "Only super administrators can create super admin users.", status_code=403
            )

        # Enforce boundary: Tenant isolation (non-super admins can only create users in their own institution)
        institution_id = actor.institution_id
        if actor.is_super_admin and actor.institution_id == uuid.UUID(
            "11111111-1111-1111-1111-111111111111"
        ):
            # If Super Admin belongs to the default tenant, allow custom institution or use default
            pass

        # Check duplicate email
        existing = await self._user_repo.get_by_email(email)
        if existing:
            raise ConflictError(f"User with email '{email}' already exists.")

        user = User(
            email=email,
            full_name=full_name,
            role=role,
            is_active=is_active,
            institution_id=institution_id,
        )
        saved = await self._user_repo.add(user)
        await self._session.flush()

        await self._audit_repo.record(
            actor_id=actor.user_id,
            action=AuditAction.USER_CREATED,
            target_id=saved.id,
            target_type=AuditTargetType.USER,
            metadata={
                "email": email,
                "role": role.value,
                "institution_id": str(institution_id),
            },
        )
        return saved

    async def update_user_role(
        self,
        actor: Principal,
        target_user_id: uuid.UUID,
        new_role: UserRole,
    ) -> User:
        user = await self._user_repo.get_by_id(target_user_id)
        if not user:
            raise NotFoundError(f"User {target_user_id} not found.")

        # Boundary checks
        if not actor.is_super_admin and user.institution_id != actor.institution_id:
            raise AppError("Access denied: Tenant isolation mismatch.", status_code=403)

        if new_role == UserRole.SUPER_ADMIN and not actor.is_super_admin:
            raise AppError(
                "Only super administrators can grant the super admin role.", status_code=403
            )

        old_role = user.role
        user.role = new_role
        await self._session.flush()

        await self._audit_repo.record(
            actor_id=actor.user_id,
            action=AuditAction.ROLE_UPDATED,
            target_id=user.id,
            target_type=AuditTargetType.USER,
            metadata={
                "old_role": old_role.value if hasattr(old_role, "value") else str(old_role),
                "new_role": new_role.value,
            },
        )
        return user

    async def toggle_user_activation(
        self,
        actor: Principal,
        target_user_id: uuid.UUID,
        suspend: bool,
    ) -> User:
        user = await self._user_repo.get_by_id(target_user_id)
        if not user:
            raise NotFoundError(f"User {target_user_id} not found.")

        # Boundary checks
        if not actor.is_super_admin and user.institution_id != actor.institution_id:
            raise AppError("Access denied: Tenant isolation mismatch.", status_code=403)

        # Super admin safety: prevent suspending self
        if target_user_id == actor.user_id:
            raise AppError("Cannot suspend/deactivate your own account.", status_code=400)

        user.is_active = not suspend
        await self._session.flush()

        action_name = AuditAction.USER_SUSPENDED if suspend else AuditAction.USER_ACTIVATED
        await self._audit_repo.record(
            actor_id=actor.user_id,
            action=action_name,
            target_id=user.id,
            target_type=AuditTargetType.USER,
            metadata={
                "suspended": suspend,
            },
        )
        return user

    async def delete_user(self, actor: Principal, target_user_id: uuid.UUID) -> None:
        user = await self._user_repo.get_by_id(target_user_id)
        if not user:
            raise NotFoundError(f"User {target_user_id} not found.")

        # Boundary checks
        if not actor.is_super_admin and user.institution_id != actor.institution_id:
            raise AppError("Access denied: Tenant isolation mismatch.", status_code=403)

        if target_user_id == actor.user_id:
            raise AppError("Cannot delete your own account.", status_code=400)

        await self._session.delete(user)
        await self._session.flush()

        await self._audit_repo.record(
            actor_id=actor.user_id,
            action=AuditAction.USER_DELETED,
            target_id=target_user_id,
            target_type=AuditTargetType.USER,
            metadata={
                "email": user.email,
            },
        )

    # --- Dashboards & Reports ---

    async def get_dashboard_overview(self, actor: Principal) -> dict[str, int]:
        inst_id = actor.institution_id

        async def _count(stmt: Any) -> int:
            return int((await self._session.execute(stmt)).scalar_one())

        teachers = await _count(
            select(func.count(User.id)).where(
                User.institution_id == inst_id, User.role.in_([UserRole.TEACHER, UserRole.FACULTY])
            )
        )
        active_assignments = await _count(
            select(func.count(TeacherAssignment.id)).where(
                TeacherAssignment.institution_id == inst_id, TeacherAssignment.active.is_(True)
            )
        )
        subjects = await _count(
            select(func.count(Subject.id)).where(Subject.institution_id == inst_id)
        )
        departments = await _count(
            select(func.count(Department.id)).where(Department.institution_id == inst_id)
        )

        return {
            "total_teachers": teachers,
            "active_assignments": active_assignments,
            "total_subjects": subjects,
            "total_departments": departments,
        }

    async def get_teachers_dashboard(self, actor: Principal) -> list[dict[str, Any]]:
        inst_id = actor.institution_id
        # Get all teachers in the institution
        stmt = (
            select(User)
            .where(
                User.institution_id == inst_id, User.role.in_([UserRole.TEACHER, UserRole.FACULTY])
            )
            .order_by(User.full_name)
        )
        teachers = (await self._session.execute(stmt)).scalars().all()

        # Load active assignments + subject details for all teachers
        now = datetime.now(UTC)
        stmt_assignments = (
            select(TeacherAssignment, Subject)
            .join(Subject, TeacherAssignment.subject_id == Subject.id)
            .where(
                TeacherAssignment.institution_id == inst_id,
                TeacherAssignment.active.is_(True),
                TeacherAssignment.effective_from <= now,
                (TeacherAssignment.effective_to.is_(None)) | (TeacherAssignment.effective_to > now),
            )
        )
        raw_assignments = (await self._session.execute(stmt_assignments)).all()

        # Map teacher_id to list of assignments
        teacher_assignments_map: dict[uuid.UUID, list[dict[str, Any]]] = {}
        for ta, sub in raw_assignments:
            teacher_assignments_map.setdefault(ta.teacher_id, []).append(
                {
                    "assignment_id": str(ta.id),
                    "subject_id": str(sub.id),
                    "subject_code": sub.subject_code,
                    "subject_name": sub.subject_name,
                    "credits": sub.credits,
                }
            )

        out = []
        for t in teachers:
            t_assigns = teacher_assignments_map.get(t.id, [])
            out.append(
                {
                    "id": str(t.id),
                    "email": t.email,
                    "full_name": t.full_name,
                    "role": t.role.value if hasattr(t.role, "value") else str(t.role),
                    "is_active": t.is_active,
                    "active_assignments_count": len(t_assigns),
                    "assignments": t_assigns,
                }
            )
        return out

    async def get_subjects_dashboard(self, actor: Principal) -> list[dict[str, Any]]:
        inst_id = actor.institution_id

        # Get all subjects in the institution
        stmt_subjects = (
            select(Subject, Department, Semester)
            .join(Department, Subject.department_id == Department.id)
            .join(Semester, Subject.semester_id == Semester.id)
            .where(Subject.institution_id == inst_id)
            .order_by(Subject.subject_code)
        )
        subjects_data = (await self._session.execute(stmt_subjects)).all()

        # Load active assignments + teacher details
        now = datetime.now(UTC)
        stmt_assignments = (
            select(TeacherAssignment, User)
            .join(User, TeacherAssignment.teacher_id == User.id)
            .where(
                TeacherAssignment.institution_id == inst_id,
                TeacherAssignment.active.is_(True),
                TeacherAssignment.effective_from <= now,
                (TeacherAssignment.effective_to.is_(None)) | (TeacherAssignment.effective_to > now),
            )
        )
        raw_assignments = (await self._session.execute(stmt_assignments)).all()

        subject_assignments_map: dict[uuid.UUID, list[dict[str, Any]]] = {}
        for ta, user in raw_assignments:
            subject_assignments_map.setdefault(ta.subject_id, []).append(
                {
                    "assignment_id": str(ta.id),
                    "teacher_id": str(user.id),
                    "teacher_email": user.email,
                    "teacher_name": user.full_name,
                }
            )

        out = []
        for sub, dept, sem in subjects_data:
            sub_assigns = subject_assignments_map.get(sub.id, [])
            out.append(
                {
                    "id": str(sub.id),
                    "subject_code": sub.subject_code,
                    "subject_name": sub.subject_name,
                    "credits": sub.credits,
                    "department_id": str(dept.id),
                    "department_code": dept.code,
                    "semester_id": str(sem.id),
                    "semester_number": sem.number,
                    "active": sub.active,
                    "active_assignments_count": len(sub_assigns),
                    "teachers": sub_assigns,
                }
            )
        return out
