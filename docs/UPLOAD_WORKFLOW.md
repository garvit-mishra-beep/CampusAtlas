# Document Upload and Processing Workflow

## 1. Request Stage
The client initiates a `POST /api/v1/documents/upload` request with `multipart/form-data` containing the file payload along with form parameters:
*   `title`
*   `source_type`
*   `priority_tier`
*   `institution_id`
*   `department_id`
*   `semester_id`
*   `subject_id`
*   `effective_date`
*   `language` (optional)

## 2. Authentication & Authorization Gate
1.  **Actor Identification:** The `X-Actor-Id` header is parsed and authenticated against the database.
2.  **Centralized Policy Engine Review:**
    *   The `PolicyEngine` validates `Permission.DOCUMENT_UPLOAD`.
    *   If the actor is a `TEACHER`, it verifies they are assigned to the target `subject_id`.
    *   Checks institutional tenancy alignment.
    *   On failure, records `UPLOAD_UNAUTHORIZED` in the audit log and returns `403 Forbidden`.

## 3. Strict Input Validation
Before saving the document or writing to storage, the `UploadDocumentService` performs:
*   **File Extension Verification:** Only `.pdf` and `.docx` are allowed.
*   **MIME Type Matching:** The request-declared Content-Type must match the allowed formats.
*   **Magic-Bytes Sniffing:** Sniffs the binary header (`%PDF` for PDFs and `PK\x03\x04` for DOCX) to prevent renaming executable or malicious files.
*   **File Size Checks:** Enforces minimum (1 KB) and maximum (configured) file size limits.
*   **Hierarchy Alignment:** Verifies that all given department, semester, and subject identifiers exist, are active, and belong to the correct institution hierarchy.
*   *Validation failures record `VALIDATION_FAILED` in the audit log.*

## 4. Persistence & Job Dispatch
1.  **Storage Write:** The file is streamed to the object storage service (MinIO/S3) under a secure, deterministic key.
2.  **Database Recording:** 
    *   Inserts a new `Document` row with the metadata and uploader ownership fields.
    *   Inserts a new `DocumentVersion` row in `LifecycleStatus.DRAFT` status and `ProcessingStatus.QUEUED`.
3.  **Audit Trail:** Writes `DOCUMENT_CREATED` to the audit log.
4.  **Background Processing:** Enqueues a content extraction and indexing task in the background worker pool (via `arq`).
