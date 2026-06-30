# REST API Specifications

## 1. Authentication Endpoints

### `POST /api/v1/auth/login`
- **Request Body**:
```json
{
  "username": "student_user",
  "password": "SecurePassword123"
}
```
- **Response**:
```json
{
  "access_token": "jwt_token_here",
  "refresh_token": "jwt_refresh_token_here",
  "token_type": "bearer"
}
```

## 2. Ingestion Endpoints

### `POST /api/v1/documents/upload`
- **Form Data**:
  - `file`: Raw binary file (PDF/DOCX/TXT).
  - `tier_level`: `1` (Institutional), `2` (Course), or `3` (Reference).
  - `department`: e.g. `"Physics"`.
- **Response**:
```json
{
  "document_id": "uuid-4567",
  "status": "queued",
  "workflow_id": "temporal-workflow-789"
}
```

## 3. Query Endpoints

### `POST /api/v1/query`
- **Request Body**:
```json
{
  "query": "What is the policy on plagiarism?",
  "session_id": "uuid-1234",
  "tier_level": 2,
  "department": "Physics"
}
```
- **Response (Streaming Event Stream)**:
  - Event payload yields tokens.
  - Final event contains citation details:
```json
{
  "event": "citations",
  "data": [
    {
      "filename": "academic_handbook.pdf",
      "page": 12,
      "section": "Academic Integrity Code"
    }
  ]
}
```
