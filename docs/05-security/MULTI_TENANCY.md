# Multi-Tenancy Architecture

SLM isolates departments and campuses using Qdrant payload filters.

## 1. Logical Isolation
All search requests construct logical query filters:

```json
{
  "filter": {
    "must": [
      { "key": "department", "match": { "value": "Physics" } },
      { "key": "tier_level", "match": { "value": 2 } }
    ]
  }
}
```

This enforces strict compartmentalization without requiring separate Qdrant collection deployments.

## 2. Infrastructure Isolation
Tier 1 official institutional documents are shared globally across the university cluster, while Tier 2/3 materials remain restricted by department scopes.
