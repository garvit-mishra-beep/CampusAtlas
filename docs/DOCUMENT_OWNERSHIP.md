# Document Ownership and Tenancy Scope

## 1. Overview
CampusAtlas enforces strict document ownership and tenancy boundaries at both the database and policy execution layers. This guarantees that academic content remains isolated by institution, department, semester, and subject, and that only authorized personnel can create, replace, or delete drafts.

## 2. Ownership Metadata Fields
For every document and document version, the system persists detailed ownership context:

*   **Document Table (`documents`):**
    *   `uploaded_by`: UUID reference to the `users` table indicating the creator of the document.
    *   `uploaded_by_role`: String value of the actor's role at upload time (`UserRole.TEACHER` or `UserRole.ADMIN`).
    *   `teacher_assignment_id`: UUID reference to the `teacher_assignments` table if uploaded by a teacher under a valid subject assignment; otherwise `None`.
*   **Document Version Table (`document_versions`):**
    *   `uploaded_by`: UUID reference to the user who uploaded this specific version.
    *   `ownership_timestamp`: UTC datetime recording when the version ownership was established.

## 3. Tenancy Scope Check Rules
All read and write access requests pass through the centralized `PolicyEngine` which checks:
1.  **Institution Tenancy:** Non-Super Admins are restricted to their own `institution_id`. Any request referencing academic entities outside their institution is rejected with a `403 Forbidden` response.
2.  **Subject Assignment Scope for Teachers:** 
    *   Teachers can only upload to subjects they are actively assigned to.
    *   The `PolicyEngine` checks that the target `subject_id` is present in the teacher's `assigned_subject_ids` (resolved via `TeacherAssignmentRepository`).

## 4. Draft Version Inheritance
Subsequent draft versions uploaded for an existing document must inherit the original uploader's context:
*   The `uploaded_by` field of the new `DocumentVersion` is set to the original document creator's ID.
*   This prevents unauthorized takeover of document threads and maintains consistent ownership history.

## 5. Deletion and Replacement Rules
*   **Teachers:** Can only delete draft versions (`LifecycleStatus.DRAFT`) or upload/replace versions on documents they *own* (`uploaded_by == principal.user_id`).
*   **Admins & Super Admins:** Can replace, publish, or delete drafts globally or across their entire institution without subject-assignment or individual ownership constraints.
