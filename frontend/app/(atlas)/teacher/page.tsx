"use client";

import { useEffect, useState } from "react";
import { RouteGuard } from "@/lib/auth/route-guard";
import { api } from "@/lib/api/client";
import { getActorToken } from "@/lib/auth/actor-token";
import { API_V1_BASE_URL } from "@/lib/config/env";
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Field } from "@/components/ui/field";
import { Badge } from "@/components/ui/badge";
import { Spinner } from "@/components/ui/spinner";
import { Alert } from "@/components/ui/alert";
import { UploadCloud, CheckCircle2, AlertCircle, Trash2, Calendar, FileText } from "lucide-react";

interface Assignment {
  id: string;
  subject_id: string;
  subject_code: string;
  subject_name: string;
  institution_id: string;
}

interface Draft {
  id: string;
  document_id: string;
  title: string;
  original_filename: string;
  mime_type: string;
  file_size: number;
  lifecycle_status: string;
  processing_status: string;
  processing_error: string | null;
  created_at: string;
}

export default function TeacherPortalPage() {
  const [assignments, setAssignments] = useState<Assignment[]>([]);
  const [drafts, setDrafts] = useState<Draft[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Upload Form State
  const [file, setFile] = useState<File | null>(null);
  const [title, setTitle] = useState("");
  const [sourceType, setSourceType] = useState("regulation");
  const [subjectId, setSubjectId] = useState("");
  const [effectiveDate, setEffectiveDate] = useState("");
  const [uploading, setUploading] = useState(false);
  const [uploadSuccess, setUploadSuccess] = useState(false);
  const [uploadError, setUploadError] = useState<string | null>(null);

  const loadData = async () => {
    try {
      setLoading(true);
      setError(null);
      
      const assignmentsData = await api.get<{ assignments: Assignment[] }>("/uploads/my-assignments");
      setAssignments(assignmentsData.assignments);
      if (assignmentsData.assignments.length > 0) {
        setSubjectId(assignmentsData.assignments[0].subject_id);
      }

      const draftsData = await api.get<{ drafts: Draft[] }>("/uploads/my-drafts");
      setDrafts(draftsData.drafts);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to load portal data.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file || !title || !subjectId || !effectiveDate) {
      setUploadError("Please fill out all required fields.");
      return;
    }

    try {
      setUploading(true);
      setUploadError(null);
      setUploadSuccess(false);

      const token = getActorToken();
      const headers = new Headers();
      if (token) {
        headers.set("X-Actor-Id", token);
      }

      const assignment = assignments.find((a) => a.subject_id === subjectId);
      if (!assignment) {
        throw new Error("Invalid subject selection.");
      }

      const formData = new FormData();
      formData.append("file", file);
      formData.append("title", title);
      formData.append("source_type", sourceType);
      formData.append("priority_tier", "2");
      formData.append("institution_id", assignment.institution_id);
      formData.append("effective_date", new Date(effectiveDate).toISOString());
      formData.append("subject_id", subjectId);

      const res = await fetch(`${API_V1_BASE_URL}/documents/upload`, {
        method: "POST",
        headers,
        body: formData,
      });

      if (!res.ok) {
        const errText = await res.text();
        let errMsg = "Upload failed.";
        try {
          const parsed = JSON.parse(errText);
          errMsg = parsed.message || parsed.detail || errMsg;
        } catch {}
        throw new Error(errMsg);
      }

      setUploadSuccess(true);
      setTitle("");
      setFile(null);
      // Reset file input
      const fileInput = document.getElementById("file-upload") as HTMLInputElement;
      if (fileInput) fileInput.value = "";

      // Reload drafts list
      const draftsData = await api.get<{ drafts: Draft[] }>("/uploads/my-drafts");
      setDrafts(draftsData.drafts);
    } catch (err: unknown) {
      setUploadError(err instanceof Error ? err.message : "Failed to upload document.");
    } finally {
      setUploading(false);
    }
  };

  const handleDelete = async (versionId: string) => {
    if (!confirm("Are you sure you want to delete this draft?")) return;
    try {
      await api.del(`/uploads/${versionId}`);
      setDrafts((prev) => prev.filter((d) => d.id !== versionId));
    } catch (err: unknown) {
      alert(err instanceof Error ? err.message : "Failed to delete draft.");
    }
  };

  return (
    <RouteGuard
      allowedRoles={["teacher", "admin", "super_admin"]}
      fallback={
        <div className="flex min-h-[60vh] items-center justify-center">
          <Spinner className="size-8 text-accent" />
        </div>
      }
    >
      <div className="mx-auto flex max-w-6xl flex-col gap-8 px-6 py-10 animate-fade-in">
        <div className="flex flex-col gap-2">
          <h1 className="font-record text-h1 font-semibold tracking-tight text-fg">Teacher Portal</h1>
          <p className="text-body text-fg-muted">
            Manage subject-specific document versions, drafts, and academic course materials.
          </p>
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
          <div className="grid grid-cols-1 gap-8 lg:grid-cols-3">
            {/* Left Column: Assignments & Upload Form */}
            <div className="flex flex-col gap-8 lg:col-span-1">
              <Card>
                <CardHeader>
                  <CardTitle>My Assignments</CardTitle>
                  <CardDescription>Courses and subjects assigned to you</CardDescription>
                </CardHeader>
                <CardContent className="flex flex-col gap-3">
                  {assignments.length === 0 ? (
                    <p className="text-sm text-fg-muted">No active subject assignments found.</p>
                  ) : (
                    assignments.map((assignment) => (
                      <div
                        key={assignment.id}
                        className="flex flex-col gap-1 rounded-[var(--radius-md)] border border-line bg-surface-sunken p-3"
                      >
                        <div className="flex items-center justify-between">
                          <span className="font-mono text-xs font-semibold text-accent">
                            {assignment.subject_code}
                          </span>
                          <Badge variant="success">Active</Badge>
                        </div>
                        <span className="text-sm font-medium text-fg">{assignment.subject_name}</span>
                      </div>
                    ))
                  )}
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <CardTitle>Upload Document</CardTitle>
                  <CardDescription>Add a new draft document version to your assigned subjects</CardDescription>
                </CardHeader>
                <CardContent>
                  <form onSubmit={handleUpload} className="flex flex-col gap-4">
                    <Field label="Document Title" required>
                      {({ id }) => (
                        <Input
                          id={id}
                          required
                          placeholder="e.g. CS-101 Syllabus Fall 2026"
                          value={title}
                          onChange={(e) => setTitle(e.target.value)}
                        />
                      )}
                    </Field>

                    <Field label="Source Type" required>
                      {({ id }) => (
                        <select
                          id={id}
                          className="w-full rounded-[var(--radius-md)] border border-line bg-surface px-3 py-2 text-sm text-fg focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
                          value={sourceType}
                          onChange={(e) => setSourceType(e.target.value)}
                        >
                          <option value="regulation">Regulation</option>
                          <option value="policy">Policy</option>
                          <option value="circular">Circular</option>
                          <option value="notice">Notice</option>
                          <option value="fee_schedule">Fee Schedule</option>
                          <option value="dept_admin_notice">Departmental Notice</option>
                        </select>
                      )}
                    </Field>

                    <Field label="Subject Scope" required>
                      {({ id }) => (
                        <select
                          id={id}
                          className="w-full rounded-[var(--radius-md)] border border-line bg-surface px-3 py-2 text-sm text-fg focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring"
                          value={subjectId}
                          onChange={(e) => setSubjectId(e.target.value)}
                        >
                          {assignments.map((assignment) => (
                            <option key={assignment.subject_id} value={assignment.subject_id}>
                              {assignment.subject_code} - {assignment.subject_name}
                            </option>
                          ))}
                        </select>
                      )}
                    </Field>

                    <Field label="Effective Date" required>
                      {({ id }) => (
                        <Input
                          id={id}
                          type="date"
                          required
                          value={effectiveDate}
                          onChange={(e) => setEffectiveDate(e.target.value)}
                        />
                      )}
                    </Field>

                    <Field label="Select Document File" required>
                      {({ id }) => (
                        <div className="flex flex-col gap-2">
                          <input
                            id={id}
                            type="file"
                            accept=".pdf,.txt,.docx"
                            required
                            onChange={(e) => setFile(e.target.files?.[0] || null)}
                            className="text-sm text-fg-muted"
                          />
                        </div>
                      )}
                    </Field>

                    {uploadSuccess && (
                      <div className="flex items-center gap-2 text-sm text-success bg-success-bg/25 border border-success/30 rounded-[var(--radius-md)] p-3">
                        <CheckCircle2 className="size-4 shrink-0" />
                        <span>Syllabus/Document draft uploaded successfully! Ingestion queued.</span>
                      </div>
                    )}

                    {uploadError && (
                      <div className="flex items-center gap-2 text-sm text-danger bg-danger-bg/25 border border-danger/30 rounded-[var(--radius-md)] p-3">
                        <AlertCircle className="size-4 shrink-0" />
                        <span>{uploadError}</span>
                      </div>
                    )}

                    <Button type="submit" loading={uploading} disabled={assignments.length === 0} className="w-full">
                      <UploadCloud className="mr-2 size-4" /> Upload Draft
                    </Button>
                  </form>
                </CardContent>
              </Card>
            </div>

            {/* Right Column: Draft Uploads Listing */}
            <div className="lg:col-span-2">
              <Card className="h-full">
                <CardHeader className="flex flex-row items-center justify-between">
                  <div>
                    <CardTitle>My Uploaded Drafts</CardTitle>
                    <CardDescription>Manage and check processing status of your draft versions</CardDescription>
                  </div>
                  <Button variant="secondary" size="sm" onClick={loadData}>
                    Refresh Statuses
                  </Button>
                </CardHeader>
                <CardContent>
                  {drafts.length === 0 ? (
                    <div className="flex flex-col items-center justify-center py-16 text-center">
                      <FileText className="size-12 text-fg-subtle mb-3" />
                      <p className="text-sm font-medium text-fg">No drafts uploaded yet</p>
                      <p className="text-xs text-fg-muted mt-1">Use the upload panel to get started.</p>
                    </div>
                  ) : (
                    <div className="overflow-x-auto">
                      <table className="w-full border-collapse text-left text-sm">
                        <thead>
                          <tr className="border-b border-line text-xs font-semibold uppercase tracking-wider text-fg-muted">
                            <th className="py-3 px-4">Title / File</th>
                            <th className="py-3 px-4">Uploaded</th>
                            <th className="py-3 px-4">Processing Status</th>
                            <th className="py-3 px-4 text-right">Actions</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-line">
                          {drafts.map((draft) => (
                            <tr key={draft.id} className="hover:bg-surface-hover/30">
                              <td className="py-3 px-4">
                                <div className="flex flex-col">
                                  <span className="font-semibold text-fg">{draft.title}</span>
                                  <span className="text-xs font-mono text-fg-muted">
                                    {draft.original_filename} ({(draft.file_size / 1024).toFixed(1)} KB)
                                  </span>
                                </div>
                              </td>
                              <td className="py-3 px-4 whitespace-nowrap text-fg-muted">
                                <div className="flex items-center gap-1.5 text-xs">
                                  <Calendar className="size-3.5" />
                                  {new Date(draft.created_at).toLocaleDateString()}
                                </div>
                              </td>
                              <td className="py-3 px-4">
                                <div className="flex items-center gap-2">
                                  {draft.processing_status === "ready_for_retrieval" ? (
                                    <Badge variant="success">Ready</Badge>
                                  ) : draft.processing_status === "failed" ? (
                                    <div className="flex flex-col">
                                      <Badge variant="danger">Failed</Badge>
                                      {draft.processing_error && (
                                        <span className="text-[10px] text-danger max-w-[150px] truncate" title={draft.processing_error}>
                                          {draft.processing_error}
                                        </span>
                                      )}
                                    </div>
                                  ) : (
                                    <div className="flex items-center gap-1.5 text-xs text-accent">
                                      <Spinner className="size-3 text-accent" />
                                      <span>Ingesting...</span>
                                    </div>
                                  )}
                                </div>
                              </td>
                              <td className="py-3 px-4 text-right">
                                {draft.lifecycle_status === "draft" && (
                                  <Button
                                    variant="secondary"
                                    size="sm"
                                    onClick={() => handleDelete(draft.id)}
                                    className="hover:border-danger hover:bg-danger-bg/10 hover:text-danger"
                                  >
                                    <Trash2 className="size-4" />
                                  </Button>
                                )}
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  )}
                </CardContent>
              </Card>
            </div>
          </div>
        )}
      </div>
    </RouteGuard>
  );
}
