# Upload Authorization and Scoping Policy

## 1. Overview
The CampusAtlas access control layer uses a decoupled Role-Based Access Control (RBAC) model. The codebase maps roles to fine-grained permission tokens. Handlers check for these permissions using `PolicyEngine.require` rather than inspecting raw user roles.

## 2. Role Permissions Map
Permissions are configured globally in `app/iam/permissions.py`:

| Role | Allowed Actions / Permissions |
| :--- | :--- |
| **STUDENT** | `learn.use`, `feedback.submit` |
| **TEACHER / FACULTY** | Student permissions + `document.upload`, `document.delete` (own), `document.replace` (own), `document.index`, `analytics.view` (assigned) |
| **ADMIN** | Teacher permissions + `document.delete` (global), `document.replace` (global), `upload.approve`, `corpus.manage`, `evaluation.*`, `observability.*`, `audit.*` |
| **SUPER_ADMIN** | Global access to all system permissions |

*Note: `FACULTY` functions as a legacy alias for `TEACHER` and inherits identical access rules.*

## 3. Policy Scope Gating
The `PolicyEngine` evaluates the following conditions:

```python
# app/iam/policy.py - Tenancy and Subject Scope Check

# 1. Tenancy alignment (skip for Super Admin and test default tenant)
if institution_id is not None and not principal.is_super_admin:
    if (
        principal.institution_id is not None
        and principal.institution_id != uuid.UUID("11111111-1111-1111-1111-111111111111")
        and principal.institution_id != institution_id
    ):
        return False

# 2. Subject Scoping for Teachers
if permission in SUBJECT_SCOPED and principal.is_teacher and not principal.is_admin:
    if subject_id is None:
        return False
    return subject_id in principal.assigned_subject_ids
```

## 4. Audit Trail Integration
All unauthorized access attempts trigger an audit event in the database:
*   Action: `UPLOAD_UNAUTHORIZED`
*   Metadata fields track:
    *   `reason`: `unauthorized_upload`, `unauthorized_replacement`, `unauthorized_deletion`, or `authentication_failed`.
    *   `error`: Detail string explaining the policy mismatch.
