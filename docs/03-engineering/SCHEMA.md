# Database Schemas

## 1. PostgreSQL Relational Schema

### Users Table
```sql
CREATE TABLE users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    username VARCHAR(100) UNIQUE NOT NULL,
    email VARCHAR(255) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    role VARCHAR(50) NOT NULL CHECK (role IN ('student', 'faculty', 'admin')),
    department VARCHAR(100) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_users_username ON users(username);
```

### Documents Table
```sql
CREATE TABLE documents (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(255) NOT NULL,
    file_path VARCHAR(512) NOT NULL,
    tier_level INT NOT NULL CHECK (tier_level IN (1, 2, 3)),
    department VARCHAR(100) NOT NULL,
    checksum VARCHAR(64) UNIQUE NOT NULL,
    uploaded_by UUID REFERENCES users(id),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_documents_tier_dept ON documents(tier_level, department);
```

### Usage Events Table
```sql
CREATE TABLE usage_events (
    id BIGSERIAL PRIMARY KEY,
    user_id UUID REFERENCES users(id),
    event_type VARCHAR(100) NOT NULL,
    query_text TEXT,
    response_text TEXT,
    latency_ms INT NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_usage_events_created_at ON usage_events(created_at);
```

## 2. Qdrant Payload Schema

Every vector upserted to the Qdrant `university_knowledge` collection contains the following payload format:

| Key | Type | Purpose | Index |
|---|---|---|---|
| `document_id` | `keyword` | Matches database document table reference | Yes |
| `document_name` | `text` | File origin reference | No |
| `page_number` | `integer` | Page coordinate for inline citations | No |
| `section_heading`| `text` | Header mapping | No |
| `chunk_type` | `keyword` | Marks standard text vs extraction types (`text`, `table`) | Yes |
| `tier_level` | `integer` | Governance access restriction (1, 2, 3) | Yes |
| `department` | `keyword` | University department owner | Yes |
| `checksum` | `keyword` | Content integrity checksum | Yes |
| `uploaded_by` | `keyword` | Uploader user UUID | No |
| `updated_at` | `keyword` | ISO Timestamp | No |
| `language` | `keyword` | Locale code | No |
| `embedding_model`| `keyword` | Identifies embedding model version | Yes |
