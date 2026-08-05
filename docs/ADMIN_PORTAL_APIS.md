# Admin Portal APIs and Dashboard Report Spec

## 1. Teacher & Subject Assignment Endpoints

### Create Teacher
*   **Method:** `POST`
*   **Path:** `/api/v1/admin/teachers`
*   **Permission Required:** `Permission.TEACHER_CREATE`
*   **Request Schema:**
    ```json
    {
      "email": "teacher@institution.edu",
      "full_name": "Teacher Name",
      "is_active": true
    }
    ```
*   **Response:** Created user details.

### Assign Subject
*   **Method:** `POST`
*   **Path:** `/api/v1/admin/teachers/assignments`
*   **Permission Required:** `Permission.TEACHER_ASSIGN_SUBJECT`
*   **Request Schema:**
    ```json
    {
      "teacher_id": "uuid",
      "subject_id": "uuid",
      "effective_from": "datetime (optional)",
      "effective_to": "datetime (optional)",
      "reason": "reason string"
    }
    ```
*   **Response:** Assignment details.

### Remove Subject/Assignment
*   **Method:** `POST`
*   **Path:** `/api/v1/admin/teachers/assignments/{assignment_id}/remove`
*   **Permission Required:** `Permission.TEACHER_REMOVE_SUBJECT`
*   **Request Schema:**
    ```json
    {
      "reason": "reason string"
    }
    ```
*   **Response:** `{"success": true}`.

### Transfer Subject
*   **Method:** `POST`
*   **Path:** `/api/v1/admin/teachers/assignments/transfer`
*   **Permission Required:** `Permission.TEACHER_TRANSFER_SUBJECT`
*   **Request Schema:**
    ```json
    {
      "subject_id": "uuid",
      "from_teacher_id": "uuid",
      "to_teacher_id": "uuid",
      "effective_from": "datetime (optional)",
      "effective_to": "datetime (optional)",
      "reason": "reason string"
    }
    ```
*   **Response:** New assignment details.

---

## 2. User & Role Management Endpoints

### List Users
*   **Method:** `GET`
*   **Path:** `/api/v1/admin/users`
*   **Permission Required:** `Permission.ROLE_MANAGE`
*   **Query Parameters:** `role` (optional UserRole filter)
*   **Response:** Array of users in the actor's institution.

### Create User
*   **Method:** `POST`
*   **Path:** `/api/v1/admin/users`
*   **Permission Required:** `Permission.USER_CREATE`
*   **Request Schema:**
    ```json
    {
      "email": "user@institution.edu",
      "full_name": "Full Name",
      "role": "student | teacher | admin",
      "is_active": true
    }
    ```
*   **Boundary Rule:** Admins cannot assign `super_admin` role.

### Update User Role
*   **Method:** `POST`
*   **Path:** `/api/v1/admin/users/{user_id}/role`
*   **Permission Required:** `Permission.ROLE_MANAGE`
*   **Request Schema:**
    ```json
    {
      "role": "new_role"
    }
    ```
*   **Boundary Rule:** Admins cannot promote users to `super_admin`.

### Toggle Suspension
*   **Method:** `POST`
*   **Path:** `/api/v1/admin/users/{user_id}/suspend`
*   **Permission Required:** `Permission.USER_SUSPEND`
*   **Request Schema:**
    ```json
    {
      "suspend": true | false
    }
    ```
*   **Safety Rule:** Users cannot suspend their own account.

### Delete User
*   **Method:** `DELETE`
*   **Path:** `/api/v1/admin/users/{user_id}`
*   **Permission Required:** `Permission.USER_DELETE`
*   **Response:** `{"deleted": true}`.

---

## 3. Dashboard Endpoints
All dashboard routes require the `Permission.AUDIT_VIEW` permission token.

### Overview Dashboard (`GET /api/v1/admin/dashboards/overview`)
Returns absolute counts of:
*   Total teachers
*   Active teacher-subject assignments
*   Total subjects
*   Total departments

### Teachers Dashboard (`GET /api/v1/admin/dashboards/teachers`)
Returns a list of all teachers, their active status, total number of active assignments, and details of each assignment (assignment ID, subject ID, subject code, subject name, credits).

### Subjects Dashboard (`GET /api/v1/admin/dashboards/subjects`)
Returns a list of all subjects in the institution, indicating whether they are active, active assignment counts, and list of assigned teachers.
