/**
 * Auth session model — the stable interface the whole app codes against.
 *
 * The backend has no real auth yet (it identifies callers via `X-Actor-Id`), so
 * today an "actor" is chosen locally and persisted. When real session auth lands,
 * only the provider implementation changes — these types, `useAuth`, and every
 * consumer stay identical.
 */

export type UserRole = "student" | "teacher" | "admin" | "super_admin";

export interface Actor {
  id: string; // UUID matching an existing backend user (X-Actor-Id)
  name: string;
  role: UserRole;
  isAdmin: boolean; // computed or set for backwards compatibility
  institutionId: string; // required by retrieval/chat requests
}

export const ROLE_PERMISSIONS: Record<UserRole, string[]> = {
  student: ["document.read"],
  teacher: [
    "document.read",
    "document.create",
    "document.delete",
    "document.replace",
    "upload.request",
  ],
  admin: [
    "document.read",
    "document.create",
    "document.delete",
    "document.replace",
    "upload.request",
    "upload.approve",
    "corpus.manage",
    "evaluation.view",
    "observability.view",
    "feedback.view",
    "audit.view",
    "teacher.create",
    "teacher.disable",
    "teacher.assign_subject",
    "teacher.remove_subject",
    "teacher.transfer_subject",
    "user.create",
    "user.suspend",
    "user.delete",
    "role.manage",
    "department.manage",
    "semester.manage",
    "subject.manage",
  ],
  super_admin: [
    "document.read",
    "document.create",
    "document.delete",
    "document.replace",
    "upload.request",
    "upload.approve",
    "corpus.manage",
    "evaluation.view",
    "observability.view",
    "feedback.view",
    "audit.view",
    "teacher.create",
    "teacher.disable",
    "teacher.assign_subject",
    "teacher.remove_subject",
    "teacher.transfer_subject",
    "user.create",
    "user.suspend",
    "user.delete",
    "role.manage",
    "department.manage",
    "semester.manage",
    "subject.manage",
    "institution.manage",
  ],
};

export type AuthStatus = "loading" | "authenticated" | "unauthenticated";

export interface AuthSession {
  status: AuthStatus;
  actor: Actor | null;
}

export interface AuthContextValue extends AuthSession {
  signIn: (actor: Actor) => void;
  signOut: () => void;
}

export const AUTH_STORAGE_KEY = "campusatlas.actor.v1";
