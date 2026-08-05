# Teacher-Subject Assignments

CampusAtlas links teacher roles to specific subjects to enforce granular security control.

## Overview

A teacher cannot upload or configure learning content globally. Instead, their permissions are subject-scoped. An assignment links a teacher (`User`) to a specific `Subject`.

## Database Enforcements

1. **Unique Active Assignments**: A teacher cannot hold multiple active assignments for the same subject simultaneously. This is enforced by a partial unique index on the database.
2. **Tenancy Constraints**: The teacher and the subject of any assignment must belong to the same institution.
3. **Soft-Delete Only**: Assignments are never hard-deleted. Instead, they are deactivated (`active = false`), allowing for full audit tracking.
