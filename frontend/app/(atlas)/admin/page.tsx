"use client";

import { useEffect, useState } from "react";
import { RouteGuard } from "@/lib/auth/route-guard";
import { api } from "@/lib/api/client";
import { useAuth } from "@/lib/auth/auth-provider";
import { usePermissions } from "@/hooks/use-permissions";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Field } from "@/components/ui/field";
import { Badge } from "@/components/ui/badge";
import { Spinner } from "@/components/ui/spinner";
import { Alert } from "@/components/ui/alert";
import { Tabs, TabsList, TabsTrigger, TabsContent } from "@/components/ui/tabs";
import {
  Users,
  BookOpen,
  UserCheck,
  Building,
  Plus,
  ArrowLeftRight,
  UserMinus,
  Ban,
  Trash2,
  Settings,
} from "lucide-react";

interface OverviewStats {
  total_teachers: number;
  active_assignments: number;
  total_subjects: number;
  total_departments: number;
}

interface TeacherRow {
  id: string;
  email: string;
  full_name: string;
  active_assignments_count: number;
  assignments: {
    id: string;
    subject_id: string;
    subject_code: string;
    subject_name: string;
    credits: number;
  }[];
}

interface SubjectRow {
  id: string;
  subject_code: string;
  subject_name: string;
  credits: number;
  active_assignments_count: number;
  teachers: {
    assignment_id: string;
    teacher_id: string;
    teacher_name: string;
    teacher_email: string;
  }[];
}

interface UserRow {
  id: string;
  email: string;
  full_name: string;
  role: string;
  is_active: boolean;
  institution_id: string;
}

export default function AdminDashboardPage() {
  const { actor, signIn } = useAuth();
  const { isSuperAdmin } = usePermissions();

  const [stats, setStats] = useState<OverviewStats | null>(null);
  const [teachers, setTeachers] = useState<TeacherRow[]>([]);
  const [subjects, setSubjects] = useState<SubjectRow[]>([]);
  const [users, setUsers] = useState<UserRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Assignment states
  const [assignTeacherId, setAssignTeacherId] = useState("");
  const [assignSubjectId, setAssignSubjectId] = useState("");
  const [assignReason, setAssignReason] = useState("Initial assignment");
  const [assignPending, setAssignPending] = useState(false);

  // Transfer states
  const [transSubjectId, setTransSubjectId] = useState("");
  const [transFromTeacherId, setTransFromTeacherId] = useState("");
  const [transToTeacherId, setTransToTeacherId] = useState("");
  const [transReason, setTransReason] = useState("Transfer");
  const [transPending, setTransPending] = useState(false);

  // User creation states
  const [createUserEmail, setCreateUserEmail] = useState("");
  const [createUserFullName, setCreateUserFullName] = useState("");
  const [createUserRole, setCreateUserRole] = useState("student");
  const [createUserPending, setCreateUserPending] = useState(false);

  const loadData = async () => {
    try {
      setLoading(true);
      setError(null);

      const statsData = await api.get<OverviewStats>("/admin/dashboards/overview");
      setStats(statsData);

      const teachersData = await api.get<TeacherRow[]>("/admin/dashboards/teachers");
      setTeachers(teachersData);
      if (teachersData.length > 0) {
        setAssignTeacherId(teachersData[0].id);
      }

      const subjectsData = await api.get<SubjectRow[]>("/admin/dashboards/subjects");
      setSubjects(subjectsData);
      if (subjectsData.length > 0) {
        setAssignSubjectId(subjectsData[0].id);
        setTransSubjectId(subjectsData[0].id);
      }

      const usersData = await api.get<{ users: UserRow[] }>("/admin/users");
      setUsers(usersData.users);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load dashboard statistics.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, [actor?.institutionId]); // reload when tenant switches

  const handleAssign = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!assignTeacherId || !assignSubjectId) return;
    try {
      setAssignPending(true);
      await api.post("/admin/teachers/assignments", {
        teacher_id: assignTeacherId,
        subject_id: assignSubjectId,
        reason: assignReason,
      });
      setAssignReason("Initial assignment");
      await loadData();
    } catch (err: unknown) {
      alert(err instanceof Error ? err.message : "Failed to assign subject.");
    } finally {
      setAssignPending(false);
    }
  };

  const handleRemoveAssignment = async (assignmentId: string) => {
    if (!confirm("Are you sure you want to deactivate/remove this assignment?")) return;
    try {
      await api.post(`/admin/teachers/assignments/${assignmentId}/remove`, {
        reason: "Admin removed assignment",
      });
      await loadData();
    } catch (err: unknown) {
      alert(err instanceof Error ? err.message : "Failed to remove assignment.");
    }
  };

  const handleTransfer = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!transSubjectId || !transFromTeacherId || !transToTeacherId) return;
    try {
      setTransPending(true);
      await api.post("/admin/teachers/assignments/transfer", {
        subject_id: transSubjectId,
        from_teacher_id: transFromTeacherId,
        to_teacher_id: transToTeacherId,
        reason: transReason,
      });
      setTransReason("Transfer");
      await loadData();
    } catch (err: unknown) {
      alert(err instanceof Error ? err.message : "Failed to transfer assignment.");
    } finally {
      setTransPending(false);
    }
  };

  const handleCreateUser = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!createUserEmail || !createUserFullName) return;
    try {
      setCreateUserPending(true);
      await api.post("/admin/users", {
        email: createUserEmail,
        full_name: createUserFullName,
        role: createUserRole,
        is_active: true,
      });
      setCreateUserEmail("");
      setCreateUserFullName("");
      await loadData();
    } catch (err: unknown) {
      alert(err instanceof Error ? err.message : "Failed to create user.");
    } finally {
      setCreateUserPending(false);
    }
  };

  const handleToggleSuspend = async (user: UserRow) => {
    if (user.id === actor?.id) {
      alert("You cannot suspend your own account!");
      return;
    }
    try {
      await api.post(`/admin/users/${user.id}/suspend`, {
        suspend: user.is_active,
      });
      await loadData();
    } catch (err: unknown) {
      alert(err instanceof Error ? err.message : "Failed to toggle suspension.");
    }
  };

  const handleDeleteUser = async (user: UserRow) => {
    if (user.id === actor?.id) {
      alert("You cannot delete your own account!");
      return;
    }
    if (!confirm(`Are you sure you want to permanently delete ${user.full_name}?`)) return;
    try {
      await api.del(`/admin/users/${user.id}`);
      await loadData();
    } catch (err: unknown) {
      alert(err instanceof Error ? err.message : "Failed to delete user.");
    }
  };

  const handleSwitchTenant = (tenantId: string) => {
    if (actor) {
      signIn({
        ...actor,
        institutionId: tenantId,
      });
    }
  };

  return (
    <RouteGuard
      allowedRoles={["admin", "super_admin"]}
      fallback={
        <div className="flex min-h-[60vh] items-center justify-center">
          <Spinner className="size-8 text-accent" />
        </div>
      }
    >
      <div className="mx-auto flex max-w-7xl flex-col gap-8 px-6 py-10 animate-fade-in">
        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
          <div className="flex flex-col gap-1">
            <h1 className="font-record text-h1 font-semibold tracking-tight text-fg flex items-center gap-2">
              <Settings className="size-8 text-accent" /> Admin Portal
            </h1>
            <p className="text-body text-fg-muted">
              Manage academic hierarchy assignments, user permissions, and view institutional intelligence.
            </p>
          </div>

          {/* Super Admin Cross-Tenant Switcher */}
          {isSuperAdmin && (
            <div className="flex items-center gap-2 rounded-[var(--radius-lg)] border border-line bg-surface p-3">
              <Building className="size-4 text-accent shrink-0" />
              <span className="text-xs font-semibold text-fg-muted">Global Tenant:</span>
              <select
                className="rounded-[var(--radius-md)] border border-line bg-surface-sunken px-2 py-1 text-xs text-fg focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
                value={actor?.institutionId}
                onChange={(e) => handleSwitchTenant(e.target.value)}
              >
                <option value="11111111-1111-1111-1111-111111111111">Default University</option>
                <option value="88888888-8888-8888-8888-888888888888">Alternative Academy</option>
                <option value="99999999-9999-9999-9999-999999999999">External Institute</option>
              </select>
            </div>
          )}
        </div>

        {error && (
          <Alert variant="danger" title="Error Loading Data">
            {error}
          </Alert>
        )}

        {loading ? (
          <div className="flex min-h-[40vh] items-center justify-center">
            <Spinner className="size-8 text-accent" />
          </div>
        ) : (
          <Tabs defaultValue="overview">
            <TabsList>
              <TabsTrigger value="overview">Overview</TabsTrigger>
              <TabsTrigger value="assignments">Syllabus Assignments</TabsTrigger>
              <TabsTrigger value="users">User Management</TabsTrigger>
            </TabsList>

            {/* TAB 1: OVERVIEW */}
            <TabsContent value="overview">
              <div className="flex flex-col gap-8">
                {/* Metric Summary Cards */}
                <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
                  <Card>
                    <CardContent className="flex items-center gap-4 p-5">
                      <div className="flex size-10 items-center justify-center rounded-[var(--radius-md)] bg-accent/10 text-accent">
                        <Users className="size-5" />
                      </div>
                      <div className="flex flex-col">
                        <span className="text-2xl font-bold text-fg">{stats?.total_teachers}</span>
                        <span className="text-xs text-fg-muted">Total Teachers</span>
                      </div>
                    </CardContent>
                  </Card>
                  <Card>
                    <CardContent className="flex items-center gap-4 p-5">
                      <div className="flex size-10 items-center justify-center rounded-[var(--radius-md)] bg-success/10 text-success">
                        <UserCheck className="size-5" />
                      </div>
                      <div className="flex flex-col">
                        <span className="text-2xl font-bold text-fg">{stats?.active_assignments}</span>
                        <span className="text-xs text-fg-muted">Active Assignments</span>
                      </div>
                    </CardContent>
                  </Card>
                  <Card>
                    <CardContent className="flex items-center gap-4 p-5">
                      <div className="flex size-10 items-center justify-center rounded-[var(--radius-md)] bg-warning/10 text-warning">
                        <BookOpen className="size-5" />
                      </div>
                      <div className="flex flex-col">
                        <span className="text-2xl font-bold text-fg">{stats?.total_subjects}</span>
                        <span className="text-xs text-fg-muted">Total Subjects</span>
                      </div>
                    </CardContent>
                  </Card>
                  <Card>
                    <CardContent className="flex items-center gap-4 p-5">
                      <div className="flex size-10 items-center justify-center rounded-[var(--radius-md)] bg-info/10 text-info">
                        <Building className="size-5" />
                      </div>
                      <div className="flex flex-col">
                        <span className="text-2xl font-bold text-fg">{stats?.total_departments}</span>
                        <span className="text-xs text-fg-muted">Total Departments</span>
                      </div>
                    </CardContent>
                  </Card>
                </div>

                {/* Teachers Overview Table */}
                <Card>
                  <CardHeader>
                    <CardTitle>Teachers Overview</CardTitle>
                    <CardDescription>Academic staff and active subject assignments count</CardDescription>
                  </CardHeader>
                  <CardContent>
                    <div className="overflow-x-auto">
                      <table className="w-full border-collapse text-left text-sm">
                        <thead>
                          <tr className="border-b border-line text-xs font-semibold uppercase tracking-wider text-fg-muted">
                            <th className="py-3 px-4">Full Name</th>
                            <th className="py-3 px-4">Email</th>
                            <th className="py-3 px-4">Active Assignments</th>
                            <th className="py-3 px-4">Assigned Subjects</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-line">
                          {teachers.map((teacher) => (
                            <tr key={teacher.id} className="hover:bg-surface-hover/30">
                              <td className="py-3 px-4 font-medium text-fg">{teacher.full_name}</td>
                              <td className="py-3 px-4 text-fg-muted">{teacher.email}</td>
                              <td className="py-3 px-4">
                                <Badge variant={teacher.active_assignments_count > 0 ? "success" : "neutral"}>
                                  {teacher.active_assignments_count}
                                </Badge>
                              </td>
                              <td className="py-3 px-4">
                                <div className="flex flex-wrap gap-1.5">
                                  {teacher.assignments.map((a) => (
                                    <span
                                      key={a.id}
                                      className="inline-flex items-center rounded-sm bg-surface-sunken px-2 py-0.5 text-xs font-semibold text-accent border border-line"
                                    >
                                      {a.subject_code}
                                    </span>
                                  ))}
                                  {teacher.assignments.length === 0 && (
                                    <span className="text-xs text-fg-subtle italic">Unassigned</span>
                                  )}
                                </div>
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </CardContent>
                </Card>
              </div>
            </TabsContent>

            {/* TAB 2: ASSIGNMENTS */}
            <TabsContent value="assignments">
              <div className="grid grid-cols-1 gap-8 lg:grid-cols-3">
                {/* Operations side panel */}
                <div className="flex flex-col gap-8 lg:col-span-1">
                  {/* Assign Form */}
                  <Card>
                    <CardHeader>
                      <CardTitle>Assign Teacher</CardTitle>
                      <CardDescription>Grant a teacher upload access to a subject</CardDescription>
                    </CardHeader>
                    <CardContent>
                      <form onSubmit={handleAssign} className="flex flex-col gap-4">
                        <Field label="Select Teacher" required>
                          {({ id }) => (
                            <select
                              id={id}
                              className="w-full rounded-[var(--radius-md)] border border-line bg-surface px-3 py-2 text-sm text-fg"
                              value={assignTeacherId}
                              onChange={(e) => setAssignTeacherId(e.target.value)}
                            >
                              {teachers.map((t) => (
                                <option key={t.id} value={t.id}>
                                  {t.full_name} ({t.email})
                                </option>
                              ))}
                            </select>
                          )}
                        </Field>

                        <Field label="Select Subject" required>
                          {({ id }) => (
                            <select
                              id={id}
                              className="w-full rounded-[var(--radius-md)] border border-line bg-surface px-3 py-2 text-sm text-fg"
                              value={assignSubjectId}
                              onChange={(e) => setAssignSubjectId(e.target.value)}
                            >
                              {subjects.map((s) => (
                                <option key={s.id} value={s.id}>
                                  {s.subject_code} - {s.subject_name}
                                </option>
                              ))}
                            </select>
                          )}
                        </Field>

                        <Field label="Reason / Notes" required>
                          {({ id }) => (
                            <Input
                              id={id}
                              required
                              value={assignReason}
                              onChange={(e) => setAssignReason(e.target.value)}
                            />
                          )}
                        </Field>

                        <Button type="submit" loading={assignPending} className="w-full">
                          <Plus className="mr-2 size-4" /> Assign Subject
                        </Button>
                      </form>
                    </CardContent>
                  </Card>

                  {/* Transfer Form */}
                  <Card>
                    <CardHeader>
                      <CardTitle>Transfer Subject</CardTitle>
                      <CardDescription>Move active subject uploads access to a new teacher</CardDescription>
                    </CardHeader>
                    <CardContent>
                      <form onSubmit={handleTransfer} className="flex flex-col gap-4">
                        <Field label="Subject" required>
                          {({ id }) => (
                            <select
                              id={id}
                              className="w-full rounded-[var(--radius-md)] border border-line bg-surface px-3 py-2 text-sm text-fg"
                              value={transSubjectId}
                              onChange={(e) => setTransSubjectId(e.target.value)}
                            >
                              {subjects.map((s) => (
                                <option key={s.id} value={s.id}>
                                  {s.subject_code} - {s.subject_name}
                                </option>
                              ))}
                            </select>
                          )}
                        </Field>

                        <Field label="From Teacher" required>
                          {({ id }) => (
                            <select
                              id={id}
                              className="w-full rounded-[var(--radius-md)] border border-line bg-surface px-3 py-2 text-sm text-fg"
                              value={transFromTeacherId}
                              onChange={(e) => setTransFromTeacherId(e.target.value)}
                            >
                              <option value="">-- Choose teacher --</option>
                              {teachers.map((t) => (
                                <option key={t.id} value={t.id}>
                                  {t.full_name} ({t.email})
                                </option>
                              ))}
                            </select>
                          )}
                        </Field>

                        <Field label="To Teacher" required>
                          {({ id }) => (
                            <select
                              id={id}
                              className="w-full rounded-[var(--radius-md)] border border-line bg-surface px-3 py-2 text-sm text-fg"
                              value={transToTeacherId}
                              onChange={(e) => setTransToTeacherId(e.target.value)}
                            >
                              <option value="">-- Choose teacher --</option>
                              {teachers.map((t) => (
                                <option key={t.id} value={t.id}>
                                  {t.full_name} ({t.email})
                                </option>
                              ))}
                            </select>
                          )}
                        </Field>

                        <Field label="Reason / Justification" required>
                          {({ id }) => (
                            <Input
                              id={id}
                              required
                              value={transReason}
                              onChange={(e) => setTransReason(e.target.value)}
                            />
                          )}
                        </Field>

                        <Button type="submit" loading={transPending} className="w-full" variant="secondary">
                          <ArrowLeftRight className="mr-2 size-4" /> Transfer Subject
                        </Button>
                      </form>
                    </CardContent>
                  </Card>
                </div>

                {/* Assignments List */}
                <div className="lg:col-span-2">
                  <Card className="h-full">
                    <CardHeader>
                      <CardTitle>Subject Assignments & Coverage</CardTitle>
                      <CardDescription>Overview of subjects and assigned teachers</CardDescription>
                    </CardHeader>
                    <CardContent className="flex flex-col gap-6">
                      {subjects.map((sub) => (
                        <div
                          key={sub.id}
                          className="flex flex-col gap-3 rounded-[var(--radius-lg)] border border-line p-4 bg-surface-sunken"
                        >
                          <div className="flex items-center justify-between border-b border-line pb-2">
                            <div className="flex items-center gap-2">
                              <span className="font-mono text-sm font-bold text-accent">
                                {sub.subject_code}
                              </span>
                              <span className="text-sm font-medium text-fg">{sub.subject_name}</span>
                            </div>
                            <Badge variant={sub.active_assignments_count > 0 ? "success" : "warning"}>
                              {sub.active_assignments_count > 0 ? "Assigned" : "Unassigned"}
                            </Badge>
                          </div>

                          <div className="flex flex-col gap-2">
                            <span className="text-xs font-semibold text-fg-muted uppercase tracking-wider">
                              Assigned Staff:
                            </span>
                            {sub.teachers.length === 0 ? (
                              <p className="text-xs text-fg-subtle italic">
                                No teachers assigned to this subject. Documents uploaded for this subject will fail scoping validation checks.
                              </p>
                            ) : (
                              <div className="flex flex-col gap-2">
                                {sub.teachers.map((t) => (
                                  <div
                                    key={t.assignment_id}
                                    className="flex items-center justify-between bg-surface rounded-[var(--radius-md)] border border-line p-2.5"
                                  >
                                    <div className="flex flex-col">
                                      <span className="text-xs font-semibold text-fg">
                                        {t.teacher_name}
                                      </span>
                                      <span className="text-[10px] text-fg-muted">{t.teacher_email}</span>
                                    </div>
                                    <Button
                                      variant="secondary"
                                      size="sm"
                                      onClick={() => handleRemoveAssignment(t.assignment_id)}
                                      className="hover:border-danger hover:text-danger hover:bg-danger-bg/10 py-1 px-2.5 h-auto text-xs"
                                    >
                                      <UserMinus className="size-3.5 mr-1" /> Deactivate
                                    </Button>
                                  </div>
                                ))}
                              </div>
                            )}
                          </div>
                        </div>
                      ))}
                    </CardContent>
                  </Card>
                </div>
              </div>
            </TabsContent>

            {/* TAB 3: USER MANAGEMENT */}
            <TabsContent value="users">
              <div className="grid grid-cols-1 gap-8 lg:grid-cols-3">
                {/* Create user panel */}
                <Card className="lg:col-span-1">
                  <CardHeader>
                    <CardTitle>Create User</CardTitle>
                    <CardDescription>Add a new student, teacher, or admin to your institution</CardDescription>
                  </CardHeader>
                  <CardContent>
                    <form onSubmit={handleCreateUser} className="flex flex-col gap-4">
                      <Field label="Email Address" required>
                        {({ id }) => (
                          <Input
                            id={id}
                            type="email"
                            required
                            placeholder="e.g. user@institution.edu"
                            value={createUserEmail}
                            onChange={(e) => setCreateUserEmail(e.target.value)}
                          />
                        )}
                      </Field>

                      <Field label="Full Name" required>
                        {({ id }) => (
                          <Input
                            id={id}
                            required
                            placeholder="e.g. John Doe"
                            value={createUserFullName}
                            onChange={(e) => setCreateUserFullName(e.target.value)}
                          />
                        )}
                      </Field>

                      <Field label="Role" required>
                        {({ id }) => (
                          <select
                            id={id}
                            className="w-full rounded-[var(--radius-md)] border border-line bg-surface px-3 py-2 text-sm text-fg"
                            value={createUserRole}
                            onChange={(e) => setCreateUserRole(e.target.value)}
                          >
                            <option value="student">Student</option>
                            <option value="teacher">Teacher</option>
                            <option value="admin">Administrator</option>
                          </select>
                        )}
                      </Field>

                      <Button type="submit" loading={createUserPending} className="w-full">
                        <Plus className="mr-2 size-4" /> Create User
                      </Button>
                    </form>
                  </CardContent>
                </Card>

                {/* Users List */}
                <Card className="lg:col-span-2">
                  <CardHeader>
                    <CardTitle>Institution Directory</CardTitle>
                    <CardDescription>Manage status, access roles, and suspension states</CardDescription>
                  </CardHeader>
                  <CardContent>
                    <div className="overflow-x-auto">
                      <table className="w-full border-collapse text-left text-sm">
                        <thead>
                          <tr className="border-b border-line text-xs font-semibold uppercase tracking-wider text-fg-muted">
                            <th className="py-3 px-4">User</th>
                            <th className="py-3 px-4">Role</th>
                            <th className="py-3 px-4">Status</th>
                            <th className="py-3 px-4 text-right">Actions</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-line">
                          {users.map((user) => (
                            <tr key={user.id} className="hover:bg-surface-hover/30">
                              <td className="py-3 px-4">
                                <div className="flex flex-col">
                                  <span className="font-semibold text-fg">{user.full_name}</span>
                                  <span className="text-xs text-fg-muted font-mono">{user.email}</span>
                                </div>
                              </td>
                              <td className="py-3 px-4 whitespace-nowrap">
                                <Badge
                                  variant={
                                    user.role === "super_admin"
                                      ? "success"
                                      : user.role === "admin"
                                        ? "warning"
                                        : user.role === "teacher"
                                          ? "info"
                                          : "neutral"
                                  }
                                >
                                  {user.role}
                                </Badge>
                              </td>
                              <td className="py-3 px-4">
                                <Badge variant={user.is_active ? "success" : "neutral"}>
                                  {user.is_active ? "Active" : "Suspended"}
                                </Badge>
                              </td>
                              <td className="py-3 px-4 text-right whitespace-nowrap">
                                <div className="flex items-center justify-end gap-2">
                                  <Button
                                    variant="secondary"
                                    size="sm"
                                    onClick={() => handleToggleSuspend(user)}
                                    disabled={user.id === actor?.id}
                                    title={user.is_active ? "Suspend User" : "Activate User"}
                                    className="px-2.5"
                                  >
                                    <Ban className="size-4" />
                                  </Button>
                                  <Button
                                    variant="secondary"
                                    size="sm"
                                    onClick={() => handleDeleteUser(user)}
                                    disabled={user.id === actor?.id}
                                    title="Delete User"
                                    className="hover:border-danger hover:text-danger hover:bg-danger-bg/10 px-2.5"
                                  >
                                    <Trash2 className="size-4" />
                                  </Button>
                                </div>
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  </CardContent>
                </Card>
              </div>
            </TabsContent>
          </Tabs>
        )}
      </div>
    </RouteGuard>
  );
}
