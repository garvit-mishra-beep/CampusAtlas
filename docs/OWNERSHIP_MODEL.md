# Document Ownership Database Model

## 1. Relational Schema Map
The database model links documents and versions directly to actors and their assignments.

```mermaid
erDiagram
    users ||--o{ documents : "creates"
    users ||--o{ document_versions : "uploads"
    users ||--o{ teacher_assignments : "has"
    teacher_assignments ||--o{ documents : "scopes"
    documents ||--|{ document_versions : "contains"
    
    users {
        uuid id PK
        string email
        string role
        uuid institution_id FK
        boolean is_active
    }
    teacher_assignments {
        uuid id PK
        uuid teacher_id FK
        uuid subject_id FK
        boolean active
    }
    documents {
        uuid id PK
        string title
        uuid institution_id FK
        uuid department_id FK
        uuid semester_id FK
        uuid subject_id FK
        uuid uploaded_by FK "users.id"
        string uploaded_by_role
        uuid teacher_assignment_id FK "teacher_assignments.id"
    }
    document_versions {
        uuid id PK
        uuid document_id FK
        string lifecycle_status
        uuid uploaded_by FK "users.id"
        datetime ownership_timestamp
    }
```

## 2. Table and Field Details

### Document Table (`documents`)
1.  **`uploaded_by`**: `Uuid`, nullable=False. Refers to the `users.id` of the creator.
2.  **`uploaded_by_role`**: `String(50)`, nullable=False. The string role of the uploader at creation time.
3.  **`teacher_assignment_id`**: `Uuid`, nullable=True. Refers to `teacher_assignments.id`. Set only for teacher uploads under active assignments. Ensures direct linkage between academic permission granting and file creation.

### Document Version Table (`document_versions`)
1.  **`uploaded_by`**: `Uuid`, nullable=False. Refers to the user who uploaded the version (or original uploader for inherited drafts).
2.  **`ownership_timestamp`**: `DateTime`, nullable=False, default=utcnow. Tracks creation date of this version ownership record.

## 3. Database Safety Measures
*   **Foreign Key Integrity:** Cascade delete constraints ensure clean cleanup when documents or versions are removed.
*   **Unique Constraints:** Unique index on `(id, institution_id)` inside the users table provides deterministic institution scoping checks.
*   **Nullable Columns Control:** Strict `nullable=False` on the metadata ownership columns prevents anonymous uploads from getting recorded without actor contexts.
