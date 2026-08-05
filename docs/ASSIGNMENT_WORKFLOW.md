# Teacher-Subject Assignment Workflows

This document describes the operational workflows for managing assignments, transfers, and status changes.

## 1. Assign Teacher

1. Verify that the subject and teacher both exist, are active, and belong to the same institution.
2. Verify that the hierarchy path of the subject is fully active and valid.
3. Check for any pre-existing active assignment for that teacher-subject pair. If one exists, reject.
4. Save the new `TeacherAssignment` row.
5. Append an `AssignmentHistory` entry with action `assignment`.

## 2. Transfer Subject

1. Get the current active assignment for the source teacher and subject. If none exists, reject.
2. Mark the current assignment as inactive (`active = false`, `effective_to = effective_from`).
3. Verify that the destination teacher exists, is active, and is in the same institution.
4. Create the new assignment for the destination teacher.
5. Append three history logs:
   - `removal` for the deactivated old assignment.
   - `assignment` for the new assignment.
   - `transfer` describing the handoff details.

## 3. Expiration / Removal

1. Locate the active assignment.
2. Set `active = false` and set the `effective_to` timestamp.
3. Append a history entry mapping the removal or expiration action.
