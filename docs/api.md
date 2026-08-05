# API Reference

This document describes the API endpoints provided by **CampusAtlas**.

---

## 1. System Endpoints

Operational and health-check endpoints exposed at the root namespace.

### Health Check
Check if the web server is running.
* **Endpoint**: `GET /health`
* **Response**: `200 OK`
  ```json
  {
    "status": "ok"
  }
  ```

### Readiness Probe
Check if external datastores (PostgreSQL, Redis, MinIO) are available.
* **Endpoint**: `GET /ready`
* **Response**: `200 OK` or `503 Service Unavailable`
  ```json
  {
    "status": "ready",
    "services": {
      "database": "up",
      "redis": "up",
      "storage": "up"
    }
  }
  ```

### Version Details
Retrieve application build details.
* **Endpoint**: `GET /version`
* **Response**: `200 OK`
  ```json
  {
    "version": "0.1.0",
    "environment": "development"
  }
  ```

---

## 2. Query Endpoints (v1)

### Ask Question
Stream RAG answers containing inline sources and citations.
* **Endpoint**: `POST /api/v1/query`
* **Request Payload**:
  ```json
  {
    "query": "What is the attendance policy for medical leave?",
    "department": "Engineering",
    "tier_level": 3
  }
  ```
* **Streaming Response format (SSE)**:
  * Content chunks:
    ```text
    data: {"type": "content", "data": "According to the student handbook, students must maintain 75% attendance"}
    ```
  * Citations footer:
    ```text
    data: {"type": "complete", "data": {"answer": "...", "citations": [{"document_name": "Handbook 2026.pdf", "page_number": 4, "section_path": "4.2.1"}]}}
    ```

---

## 3. Document Administrative Endpoints (v1)

### Upload Document
Upload a document to the ingestion queue. Creates a new `draft` version.
* **Endpoint**: `POST /api/v1/documents`
* **Content-Type**: `multipart/form-data`
* **Payload**:
  * `file`: File binary (PDF, DOCX, TXT)
  * `title`: "Student Handbook 2026"
  * `source_type`: "regulation"
  * `priority_tier`: 2
  * `department`: null
* **Response**: `202 Accepted`
  ```json
  {
    "document_id": "8f39a7b6-cc7b-4efb-867c-d6b35d886910",
    "version_number": 1,
    "status": "draft",
    "job_id": "job_doc_parse_8f39a7b6"
  }
  ```

### Ingestion Status
Retrieve processing or index status for a specific version.
* **Endpoint**: `GET /api/v1/documents/{id}/status`
* **Response**: `200 OK`
  ```json
  {
    "document_id": "8f39a7b6-cc7b-4efb-867c-d6b35d886910",
    "version": 1,
    "status": "indexed",
    "error_message": null
  }
  ```

### Publish Document Version
Promote a draft document to `active`.
* **Endpoint**: `POST /api/v1/documents/{id}/publish`
* **Response**: `200 OK`
  ```json
  {
    "document_id": "8f39a7b6-cc7b-4efb-867c-d6b35d886910",
    "status": "active"
  }
  ```

### Retire Document
Mark an active document as `retired` to exclude it from future queries.
* **Endpoint**: `POST /api/v1/documents/{id}/retire`
* **Response**: `200 OK`
  ```json
  {
    "document_id": "8f39a7b6-cc7b-4efb-867c-d6b35d886910",
    "status": "retired"
  }
  ```
