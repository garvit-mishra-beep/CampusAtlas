# Session & Context State Management

> [!NOTE]
> **MVP Limitation**: SLM does not use persistent agent memory or long-term vector profiles of user behavior. All memory is scoped strictly to active Redis-based session caching.

## 1. Session Cache Structure
Every chat session stores the following key-value data structure in Redis:

```json
{
  "session_id": "uuid-1234",
  "active_subject": "PHYS_101",
  "department": "Physics",
  "history": [
    {
      "role": "user",
      "content": "When is the mid-term exam?"
    },
    {
      "role": "assistant",
      "content": "The mid-term is on Oct 14th in Room 302 [Document: syllabus.pdf]."
    }
  ],
  "last_retrieved_sources": [
    {
      "doc_name": "syllabus.pdf",
      "page": 2,
      "checksum": "abcde12345"
    }
  ]
}
```

## 2. TTL (Time-To-Live) Policy
- Session contexts are stored in Redis with a TTL of **2 hours** since the last activity.
- Anonymous queries (not tied to a session ID) have a TTL of **0**.
- Users can request session clearing at any time via `DELETE /api/v1/sessions/{id}`.
