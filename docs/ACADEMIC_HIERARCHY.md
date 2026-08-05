# CampusAtlas Academic Hierarchy

The CampusAtlas Academic Hierarchy defines the structural components that power institutional scope and security context.

## Structure Overview

The hierarchy is structured from the macro level (institutions) down to micro levels (subjects):

```
Institution (Tenant)
└── Department
    └── Semester
        └── Subject
            └── Teacher Assignment (IAM Permission Scope)
```

Every entity in the system belongs to exactly one `Institution`. 

## Tenancy Isolation

Multi-tenancy isolation is enforced at the database level using composite foreign keys. Instead of merely referencing parent IDs, tables reference composite keys containing `institution_id` (e.g. referencing `(department_id, institution_id)`). This guarantees that child records can never drift into a different tenant/institution than their parents.
