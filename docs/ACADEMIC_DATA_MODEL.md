# Academic Hierarchy Data Model

This document specifies the database tables and columns used to model the Academic Hierarchy in CampusAtlas.

## Tables

### `institutions`
- `id` (UUID, Primary Key)
- `code` (VARCHAR, Unique, Indexed)
- `name` (VARCHAR)
- `short_name` (VARCHAR)
- `active` (BOOLEAN)
- `created_at` (TIMESTAMP WITH TIMEZONE)
- `updated_at` (TIMESTAMP WITH TIMEZONE)

### `departments`
- `id` (UUID, Primary Key)
- `institution_id` (UUID, Foreign Key)
- `code` (VARCHAR, Indexed)
- `name` (VARCHAR)
- `active` (BOOLEAN)
- **Constraints**:
  - Unique constraint on `(institution_id, code)`
  - Unique constraint on `(id, institution_id)`

### `semesters`
- `id` (UUID, Primary Key)
- `institution_id` (UUID)
- `department_id` (UUID)
- `number` (INTEGER)
- `title` (VARCHAR)
- `active` (BOOLEAN)
- **Constraints**:
  - Foreign key on `(department_id, institution_id)` referencing `departments(id, institution_id)`
  - Unique constraint on `(id, department_id, institution_id)`

### `subjects`
- `id` (UUID, Primary Key)
- `institution_id` (UUID)
- `department_id` (UUID)
- `semester_id` (UUID)
- `subject_code` (VARCHAR, Indexed)
- `subject_name` (VARCHAR)
- `credits` (INTEGER)
- `active` (BOOLEAN)
- **Constraints**:
  - Foreign key on `(semester_id, department_id, institution_id)` referencing `semesters(id, department_id, institution_id)`
  - Unique constraint on `(department_id, subject_code)`
  - Unique constraint on `(id, institution_id)`

### `teacher_assignments`
- `id` (UUID, Primary Key)
- `institution_id` (UUID)
- `teacher_id` (UUID, Foreign Key referencing `users(id)`)
- `subject_id` (UUID)
- `assigned_by` (UUID, Foreign Key referencing `users(id)`)
- `assigned_at` (TIMESTAMP WITH TIMEZONE)
- `effective_from` (TIMESTAMP WITH TIMEZONE)
- `effective_to` (TIMESTAMP WITH TIMEZONE, Nullable)
- `active` (BOOLEAN)
- **Constraints**:
  - Foreign key on `(subject_id, institution_id)` referencing `subjects(id, institution_id)`
  - Foreign key on `(teacher_id, institution_id)` referencing `users(id, institution_id)`
  - Partial Unique Index `uq_teacher_active_assignment` on `(teacher_id, subject_id)` where `active = true`

### `assignment_history`
- `id` (UUID, Primary Key)
- `institution_id` (UUID, Foreign Key referencing `institutions(id)`)
- `assignment_id` (UUID, Foreign Key referencing `teacher_assignments(id)`, Nullable, SET NULL)
- `teacher_id` (UUID, Foreign Key referencing `users(id)`)
- `subject_id` (UUID, Foreign Key referencing `subjects(id)`)
- `action` (VARCHAR) - e.g. `assignment`, `transfer`, `removal`, `reactivation`, `expiration`
- `actor_id` (UUID, Foreign Key referencing `users(id)`)
- `reason` (TEXT)
- `created_at` (TIMESTAMP WITH TIMEZONE)
