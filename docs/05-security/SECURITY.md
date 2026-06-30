# Security Policy

## 1. Authentication
All API endpoints (except login) require a signed JWT token passed in the header:
`Authorization: Bearer <access_token>`

## 2. File Path Traversal Protections
Ensure all file retrievals validate that requested paths remain strictly within the target department directory.
```python
def get_secure_path(base_dir: str, file_path: str) -> str:
    resolved = os.path.abspath(os.path.join(base_dir, file_path))
    if not resolved.startswith(os.path.abspath(base_dir)):
        raise PermissionError("Access Denied: Path Traversal Attempt")
    return resolved
```

## 3. Tier-based access control
Qdrant vectors are query-filtered using payload checks:
`filter={"must": [{"key": "tier_level", "match": {"value": user_tier}}]}`


## Related Documents
- [Multi-Tenancy](MULTI_TENANCY.md)
- [Data Ingestion Poisoning](DATA_POISONING.md)
