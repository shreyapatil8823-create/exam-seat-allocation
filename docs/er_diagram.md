# ER Diagram & Relational Schema

Database: `exam_seat_allocation` (MySQL 8, InnoDB, utf8mb4)

## 1. ER diagram (Mermaid)

Paste the block below into <https://mermaid.live> or view it on GitHub / VS Code
(Markdown Preview Mermaid Support extension) to render the diagram. Export as PNG for the report.

```mermaid
erDiagram
    DEPARTMENTS ||--o{ STUDENTS : "has"
    DEPARTMENTS ||--o{ SUBJECTS : "offers"
    SUBJECTS ||--o{ EXAMINATIONS : "examined in"
    EXAMINATIONS ||--o{ EXAM_ENROLLMENTS : "lists"
    STUDENTS ||--o{ EXAM_ENROLLMENTS : "registers"
    EXAM_HALLS ||--|{ SEATS : "contains"
    EXAM_ENROLLMENTS ||--o| SEAT_ALLOCATIONS : "is seated by"
    SEATS ||--o{ SEAT_ALLOCATIONS : "assigned in"
    EXAMINATIONS ||--o{ ALLOCATION_RUNS : "audited by"
    ADMIN_USERS |o--o{ ALLOCATION_RUNS : "performs"
    ALLOCATION_RUNS |o--o{ SEAT_ALLOCATIONS : "created"

    DEPARTMENTS {
        int dept_id PK
        varchar dept_code UK
        varchar dept_name UK
        varchar hod_name
    }
    STUDENTS {
        int student_id PK
        varchar usn UK "CHECK format"
        varchar full_name
        int dept_id FK
        tinyint semester "CHECK 1-8"
        char section
        date date_of_birth "nullable"
        varchar password_hash
        bool must_change_password
        varchar email UK
        varchar phone
    }
    SUBJECTS {
        int subject_id PK
        varchar subject_code UK
        varchar subject_name
        int dept_id FK
        tinyint semester
        tinyint credits "CHECK 1-6"
    }
    EXAMINATIONS {
        int exam_id PK
        int subject_id FK
        varchar exam_name
        enum exam_type
        char academic_year
        date exam_date
        time start_time
        time end_time "CHECK end > start"
    }
    EXAM_HALLS {
        int hall_id PK
        varchar hall_code UK
        varchar hall_name
        varchar building
        varchar room_number
        tinyint num_rows
        tinyint num_cols
        smallint capacity "GENERATED rows*cols"
        bool is_active
    }
    SEATS {
        int seat_id PK
        int hall_id FK
        tinyint row_no
        tinyint col_no
        smallint seat_no
        varchar seat_label
        bool is_active
    }
    EXAM_ENROLLMENTS {
        int enrollment_id PK
        int exam_id FK
        int student_id FK
        timestamp enrolled_at
    }
    SEAT_ALLOCATIONS {
        int allocation_id PK
        int exam_id FK
        int student_id FK
        int seat_id FK
        int run_id FK
        timestamp allocated_at
    }
    ALLOCATION_RUNS {
        int run_id PK
        int exam_id FK
        int admin_id FK
        enum action
        enum status
        smallint enrolled_count
        smallint allocated_count
        smallint unallocated_count
        varchar halls_used
        varchar message
    }
    ADMIN_USERS {
        int admin_id PK
        varchar username UK
        varchar password_hash
        varchar full_name
        bool must_change_password
        datetime last_login
    }
```

## 2. Entities and relationships in words (Chen notation summary)

| Relationship | Cardinality | Participation | Implemented by |
|---|---|---|---|
| Department **has** Student | 1 : N | Student total | `students.dept_id` FK, `ON DELETE RESTRICT` |
| Department **offers** Subject | 1 : N | Subject total | `subjects.dept_id` FK |
| Subject **examined in** Examination | 1 : N | Examination total | `examinations.subject_id` FK |
| Student **enrolls in** Examination | M : N | partial both sides | associative entity `exam_enrollments`, `UNIQUE(exam_id, student_id)` |
| Hall **contains** Seat | 1 : N (weak entity) | Seat total | `seats.hall_id` FK `ON DELETE CASCADE`, `UNIQUE(hall_id,row_no,col_no)` |
| Enrollment **is seated at** Seat | ternary Student × Exam × Seat | partial | `seat_allocations` with composite FK `(exam_id, student_id) → exam_enrollments` |
| Examination **audited by** Allocation run | 1 : N | partial | `allocation_runs.exam_id` FK |
| Admin **performs** Allocation run | 1 : N | partial | `allocation_runs.admin_id` FK `ON DELETE SET NULL` |

`SEATS` is a weak entity in concept (identified by hall + row + column); a surrogate key
`seat_id` is added for convenient foreign-key references, while the natural key is kept as a
`UNIQUE` constraint.

## 3. Relational schema

Primary keys are **bold**, foreign keys are *italic*.

```
DEPARTMENTS     (**dept_id**, dept_code, dept_name, hod_name, created_at)
STUDENTS        (**student_id**, usn, full_name, *dept_id*, semester, date_of_birth, email, phone, created_at, updated_at)
SUBJECTS        (**subject_id**, subject_code, subject_name, *dept_id*, semester, credits)
EXAMINATIONS    (**exam_id**, *subject_id*, exam_name, exam_type, academic_year, exam_date, start_time, end_time, created_at)
EXAM_HALLS      (**hall_id**, hall_code, hall_name, building, room_number, floor_no, num_rows, num_cols, capacity†, is_active)
SEATS           (**seat_id**, *hall_id*, row_no, col_no, seat_no, seat_label, is_active)
EXAM_ENROLLMENTS(**enrollment_id**, *exam_id*, *student_id*, enrolled_at)
SEAT_ALLOCATIONS(**allocation_id**, *exam_id*, *student_id*, *seat_id*, *run_id*, allocated_at)
                  FK (exam_id, student_id) → EXAM_ENROLLMENTS(exam_id, student_id)
ALLOCATION_RUNS (**run_id**, *exam_id*, *admin_id*, action, status, enrolled_count, allocated_count,
                  unallocated_count, halls_used, message, run_at)
ADMIN_USERS     (**admin_id**, username, password_hash, full_name, must_change_password, last_login, created_at)
```
† `capacity` is a STORED generated column = `num_rows * num_cols`.

### Candidate / alternate keys

| Table | Alternate keys (UNIQUE) |
|---|---|
| departments | dept_code, dept_name |
| students | usn, email |
| subjects | subject_code |
| examinations | (subject_id, exam_date, start_time) |
| exam_halls | hall_code, (building, room_number) |
| seats | (hall_id, row_no, col_no), (hall_id, seat_no), (hall_id, seat_label) |
| exam_enrollments | (exam_id, student_id) |
| seat_allocations | (exam_id, student_id), (exam_id, seat_id) |
| admin_users | username |

## 4. Views

| View | Purpose |
|---|---|
| `v_allocation_details` | 7-table join: allocation + exam + subject + student + department + seat + hall. Used by reports, slips and the student portal. |
| `v_exam_allocation_status` | Enrolled vs allocated counts per exam and a derived status (NO ENROLLMENTS / PENDING / PARTIAL / COMPLETE). |
| `v_hall_inventory` | Physical capacity, generated seats, active seats and disabled seats per hall. |

## 5. Triggers and stored procedure

| Object | Event | Rule enforced |
|---|---|---|
| `trg_enroll_no_overlap` | BEFORE INSERT exam_enrollments | A student cannot be enrolled in two time-overlapping exams. |
| `trg_alloc_validate` | BEFORE INSERT seat_allocations | Seat/hall must be active; seat not used by an overlapping exam; student not seated in an overlapping exam. |
| `trg_alloc_no_update` | BEFORE UPDATE seat_allocations | Allocations are immutable (reallocate = delete + insert in one transaction). |
| `trg_exam_reschedule` | BEFORE UPDATE examinations | Cannot reschedule an allocated exam, or into a slot that clashes for an enrolled student. |
| `trg_seat_deactivate` | BEFORE UPDATE seats | Cannot disable a seat that holds allocations. |
| `sp_generate_seats(hall_id)` | procedure | Generates `rows × cols` seats with labels A1…; called by seed and by the app when a hall is created/resized. |

Overlap test used everywhere (two intervals on the same date overlap when):

```
e1.exam_date = e2.exam_date AND e1.start_time < e2.end_time AND e1.end_time > e2.start_time
```

This correctly treats back-to-back exams (09:30–12:30 and 12:30–15:30) as **not** overlapping
and partially overlapping exams (09:30–12:30 and 10:30–13:30) as overlapping.
