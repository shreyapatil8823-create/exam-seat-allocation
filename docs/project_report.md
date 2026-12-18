# EXAM SEAT ALLOCATION SYSTEM
### A DBMS Mini-Project Report

---

**Submitted in partial fulfilment of the requirements for the DBMS Laboratory with Mini Project**
**Bachelor of Engineering in Computer Science and Engineering**

| | |
|---|---|
| Submitted by | `<Student Name>` — `<USN>` |
| | `<Student Name>` — `<USN>` |
| Under the guidance of | `<Guide Name>`, `<Designation>`, Dept. of CSE |
| Institution | `<College Name>`, `<City>` |
| Academic year | 2026-27 |

*(Replace the placeholders above before submission.)*

---

## Abstract

Allocating seats for semester examinations is a recurring, error-prone task for a college
examination cell. Manual spreadsheets frequently produce double-booked benches, students
scheduled for two papers at once, halls filled beyond capacity and last-minute seating charts
that do not match reality. This project implements a web-based **Exam Seat Allocation System**
using **Python Flask**, **MySQL 8** and **Bootstrap 5**. It maintains departments, students,
subjects, examination schedules, halls and their physical seats in a normalized (3NF) relational
database, and allocates seats automatically using a deterministic, transactional algorithm.
Business rules — one seat per student per exam, one student per seat, no overlapping exams for a
student, no seat shared by overlapping exams, enrollment before allocation, and hall capacity —
are enforced at three levels: declarative constraints (PK, FK, UNIQUE, CHECK), triggers, and
application transactions with locking. The system produces hall-wise printable seating plans,
student-wise reports, CSV exports, student timetables and printable seat allotment slips, and
provides a student portal for seat lookup by USN. The project demonstrates core DBMS concepts
including ER modelling, normalization, referential integrity, joins, aggregates, subqueries,
views, stored procedures, triggers, indexes, transactions and concurrency control.

## 1. Introduction

Every semester an examination cell must decide where hundreds of students sit for every paper.
Rooms are shared by several departments, examinations of different subjects may run at the same
time, and some benches are unusable. A DBMS is the natural tool: the data is highly relational,
the rules are integrity constraints, and the allocation must be atomic. This project builds a
complete system around a carefully designed MySQL schema and exposes it through a clean,
responsive web interface for administrators and students.

## 2. Problem Statement

Design and implement a database-backed application that stores student, department, subject,
examination and hall records; schedules examinations by date and time; and automatically assigns
enrolled students to physical seats so that:

1. a student gets at most one seat per examination;
2. a seat is not given to two students in the same examination;
3. a student is never seated in two time-overlapping examinations;
4. a physical seat is never used by two examinations whose time slots overlap (including partial overlaps);
5. no hall exceeds its available seating capacity;
6. only enrolled students are allocated;

and to generate seat lookups, hall seating plans and reports.

## 3. Objectives

- Model the domain with an ER diagram and implement it as a 3NF relational schema.
- Enforce integrity with PK, FK, UNIQUE, NOT NULL, CHECK constraints and triggers.
- Provide CRUD modules for all master data with integrity-aware deletion.
- Implement an automatic, deterministic, transactional seat allocation algorithm.
- Produce printable A4 hall seating plans, seat slips and student-wise reports.
- Provide secure, role-based access (administrator and student).
- Demonstrate joins, aggregation, GROUP BY/HAVING, subqueries, views, indexes and transactions.

## 4. Existing System and Limitations

In most colleges seating is prepared with spreadsheets and notice-board printouts.

| Limitation | Consequence |
|---|---|
| No integrity checks | Same bench assigned twice; clashes detected only on exam day |
| Manual copy-paste between sheets | Typos in USNs, missing students |
| No notion of time overlap | Shared halls double-booked when papers partially overlap |
| Hard to re-plan | A change in one hall forces redoing everything |
| No audit trail | Nobody knows which version is final or who changed it |
| Students depend on notice boards | Crowding, wrong halls, last-minute confusion |

## 5. Proposed System

A three-tier web application:

- **Presentation tier:** Jinja2 templates, Bootstrap 5, vanilla JavaScript, Chart.js.
- **Application tier:** Flask blueprints for authentication, master data, examinations,
  enrollments, allocation, reports and the student portal; a dedicated allocation service.
- **Data tier:** MySQL 8 (InnoDB) with constraints, triggers, a stored procedure and views.

Key improvements: rules are enforced by the database itself; allocation is one atomic, repeatable
operation; overlapping papers can safely share halls; every run is audited; students look up their
own seats online.

## 6. Hardware and Software Requirements

| Hardware (minimum) | |
|---|---|
| Processor | Intel Core i3 / AMD Ryzen 3 or better |
| RAM | 4 GB (8 GB recommended with MySQL Workbench open) |
| Disk | 2 GB free (MySQL server + project) |
| Display | 1366 × 768 or higher |

| Software | Version |
|---|---|
| Operating system | Windows 11 (also runs on Linux/macOS) |
| Python | 3.10 or newer |
| MySQL Server + Workbench | 8.0.16 or newer (CHECK constraints enforced) |
| Flask / Flask-WTF / Werkzeug | 3.x / 1.2+ / 3.x |
| mysql-connector-python | 8.3 or newer |
| Browser | Chrome / Edge (recommended for printing) |
| Editor | Visual Studio Code |

## 7. Requirements

### 7.1 Functional requirements

| ID | Requirement |
|---|---|
| FR1 | Administrator logs in with username and password; student logs in with USN and password. |
| FR2 | Administrator manages departments, students, subjects, examinations and halls (add / edit / view / delete). |
| FR3 | Creating or resizing a hall generates its physical seats; individual seats can be disabled. |
| FR4 | Administrator enrolls students in an examination individually or by department + semester. |
| FR5 | Administrator runs automatic allocation for an exam over selected halls, with options for partial allocation and confirmed reallocation, and can clear allocations. |
| FR6 | System shows a summary: enrolled, allocated, unallocated, halls used, skipped clashes. |
| FR7 | Hall-wise seating plan for any exam and hall, printable on A4. |
| FR8 | Student-wise allocation report with filters, print and CSV export; list of unallocated students. |
| FR9 | USN lookup for administrators; student portal showing seats and timetable; printable seat slip. |
| FR10 | Dashboard with counts, upcoming exams, allocation charts and recent runs; allocation history page. |

### 7.2 Non-functional requirements

| Category | Requirement |
|---|---|
| Integrity | Business rules enforced by the DBMS; failed allocations leave no partial data. |
| Security | Hashed passwords, session auth, role checks, CSRF tokens, parameterized SQL, secrets in `.env`. |
| Performance | Allocation of hundreds of students completes in well under a second (indexed overlap checks, bulk insert). |
| Usability | Responsive layout, inline validation, clear alerts and empty states. |
| Reproducibility | Same database state + same inputs ⇒ same seating. |
| Maintainability | Modular blueprints, one SQL helper layer, documented schema, automated tests. |

## 8. System Architecture

```
 Browser (Admin / Student)
     │  HTTPS (HTTP in local dev) + session cookie + CSRF token
     ▼
 Flask application  ─ app.py (factory, error handlers, filters)
     ├─ auth.py               login / logout / roles / change password
     ├─ routes/dashboard.py   summary cards & charts
     ├─ routes/masters.py     departments, subjects, halls, seats
     ├─ routes/students.py    student CRUD & profile
     ├─ routes/exams.py       examinations & enrollments
     ├─ routes/allocation.py  allocation, history, reports, seating, lookup
     ├─ routes/portal.py      student pages & seat slip
     ├─ allocation_service.py transactional allocation algorithm
     ├─ validators.py         server-side validation
     └─ db.py                 pooled mysql-connector, query helpers, transactions
     ▼
 MySQL 8 (InnoDB) ─ tables · constraints · triggers · sp_generate_seats · views
```

## 9. Use-Case Descriptions

| Use case | Actor | Main flow | Alternate / error flows |
|---|---|---|---|
| UC1 Log in | Admin, Student | Enter credentials → session created → dashboard / portal | Wrong credentials → error; missing CSRF token → 400 |
| UC2 Manage students | Admin | List → add/edit form → validate → save | Duplicate USN / invalid format → message; delete with enrollments → refused |
| UC3 Schedule exam | Admin | Choose subject, date, times → save | End ≤ start, duration out of range → message; rescheduling an allocated exam → trigger refuses |
| UC4 Manage hall | Admin | Enter rows × columns → hall + seats created | Hall has allocations → resize/deactivate refused |
| UC5 Enroll students | Admin | Pick exam → enroll department/semester or single USN | Students with a clashing exam skipped and listed |
| UC6 Allocate seats | Admin | Pick exam → tick halls → Allocate → summary | Insufficient seats → rollback; already allocated → needs confirmation; no enrollments → message |
| UC7 Print seating plan | Admin | Pick exam (and hall) → Print | No allocations → empty state |
| UC8 Look up seat | Student | Log in with USN + password → see hall, room, row, column, seat → print slip | Seat not yet allocated → "pending" notice |

## 10. ER Diagram

See **`docs/er_diagram.md`** for the full Mermaid ER diagram (render it at mermaid.live and insert
the PNG here), cardinalities and participation constraints.

Entities: DEPARTMENTS, STUDENTS, SUBJECTS, EXAMINATIONS, EXAM_HALLS, SEATS (weak entity of hall),
EXAM_ENROLLMENTS (M:N associative), SEAT_ALLOCATIONS (ternary student × exam × seat),
ALLOCATION_RUNS (audit), ADMIN_USERS.

## 11. Relational Schema

```
DEPARTMENTS(dept_id PK, dept_code UK, dept_name UK, hod_name, created_at)
STUDENTS(student_id PK, usn UK, full_name, dept_id FK→DEPARTMENTS, semester, section, date_of_birth nullable, password_hash, must_change_password, email UK, phone, created_at, updated_at)
SUBJECTS(subject_id PK, subject_code UK, subject_name, dept_id FK→DEPARTMENTS, semester, credits)
EXAMINATIONS(exam_id PK, subject_id FK→SUBJECTS, exam_name, exam_type, academic_year, exam_date, start_time, end_time, created_at)
EXAM_HALLS(hall_id PK, hall_code UK, hall_name, building, room_number, floor_no, num_rows, num_cols, capacity GENERATED, is_active)
SEATS(seat_id PK, hall_id FK→EXAM_HALLS, row_no, col_no, seat_no, seat_label, is_active)
EXAM_ENROLLMENTS(enrollment_id PK, exam_id FK→EXAMINATIONS, student_id FK→STUDENTS, enrolled_at)
SEAT_ALLOCATIONS(allocation_id PK, exam_id FK, student_id FK, seat_id FK→SEATS, run_id FK→ALLOCATION_RUNS, allocated_at,
                 (exam_id, student_id) FK→EXAM_ENROLLMENTS)
ALLOCATION_RUNS(run_id PK, exam_id FK, admin_id FK→ADMIN_USERS, action, status, enrolled_count, allocated_count, unallocated_count, halls_used, message, run_at)
ADMIN_USERS(admin_id PK, username UK, password_hash, full_name, must_change_password, last_login, created_at)
```

## 12. Normalization

**Unnormalized starting point** — a single exam-cell sheet:

`(USN, Name, DeptCode, DeptName, Sem, Subjects{Code, Name, Date, Time, Hall, Building, Row, Col})`

**1NF** — remove the repeating group: one row per student per subject. Every attribute atomic;
key = (USN, SubjectCode).

**2NF** — remove partial dependencies on the composite key:
- `USN → Name, DeptCode, DeptName, Sem` (depends on part of the key) → STUDENT relation
- `SubjectCode → SubjectName, Date, Time` → SUBJECT/EXAMINATION relation
- `(USN, SubjectCode) → Hall, Row, Col` stays in the allocation relation.

**3NF** — remove transitive dependencies:
- In STUDENT, `USN → DeptCode → DeptName` → move department attributes to DEPARTMENTS.
- In allocation, `(Hall, Row, Col) → Building, RoomNumber` → move hall attributes to EXAM_HALLS and
  model each bench as a SEATS tuple; allocations store only `seat_id`.
- Examination timing depends on the exam sitting, not the subject (a subject may have a make-up
  exam), so EXAMINATIONS is separated from SUBJECTS.

**Result:** every non-key attribute in every table depends on the key, the whole key and nothing but
the key. All tables are in 3NF; with single-attribute surrogate keys and the stated alternate keys,
they also satisfy BCNF in practice (every determinant is a candidate key).
The only derived attribute is `exam_halls.capacity`, a generated column that MySQL keeps consistent.

## 13. Database Constraints

| Rule | Mechanism |
|---|---|
| Unique USN, subject code, hall code, username | `UNIQUE` |
| USN format `1XX23CS001`, semester 1–8, credits 1–6, rows 1–26, cols 1–20, end > start | `CHECK` (MySQL ≥ 8.0.16) |
| Student belongs to an existing department, etc. | `FOREIGN KEY … ON DELETE RESTRICT` |
| Seats disappear with their hall | `FOREIGN KEY … ON DELETE CASCADE` |
| One seat per student per exam | `UNIQUE (exam_id, student_id)` |
| One student per seat per exam | `UNIQUE (exam_id, seat_id)` |
| Only enrolled students allocated | composite FK `(exam_id, student_id) → exam_enrollments` |
| No overlapping exams for a student | trigger `trg_enroll_no_overlap` + `trg_alloc_validate` |
| Seat not shared by overlapping exams | trigger `trg_alloc_validate` + allocation query + named lock |
| Hall capacity | capacity generated from grid; only existing active seats can be allocated |
| No reschedule after allocation / into a clash | trigger `trg_exam_reschedule` |
| Broken seat with allocations can't be disabled | trigger `trg_seat_deactivate` |

**Limitation of declarative constraints.** Rules that compare a row with *other* rows over a time
interval cannot be written as CHECK constraints, and MySQL has no exclusion constraints. Triggers
check them, but under concurrent transactions two triggers could each see the other's row as
not-yet-committed. The application therefore serialises all allocations with a MySQL named lock
(`GET_LOCK`) inside an explicit transaction, so the trigger checks always run against a stable state.

## 14. Module Descriptions

| Module | Description |
|---|---|
| Authentication | Admin and student login, logout, session timeout (2 h), change password, default-password banner. |
| Dashboard | Six summary cards, stacked bar chart (seated vs pending per exam), doughnut (seated per department), upcoming exams, recent runs. |
| Departments / Subjects | CRUD with counts of dependent rows; deletion refused while referenced. |
| Students | Filterable register (department, semester, USN/name search), add/edit with validation, profile with exams and seats. |
| Halls & Seats | Hall cards with mini seat grid; add/edit (seats regenerated on resize); seat map to disable/enable benches. |
| Examinations | Schedule list (all/upcoming/past) with allocation status; create/edit with duration and time-window validation. |
| Enrollments | Per-exam list; bulk enroll by department + semester (clashes skipped and reported); single USN; remove. |
| Seat Allocation | Exam list with status, hall picker with free-seat meters and live capacity check, options, summary card, clear allocations. |
| Allocation History | Every ALLOCATE / REALLOCATE / CLEAR / FAILED attempt with counts, halls and admin. |
| Reports | Student-wise report (print, CSV, unallocated list), hall-wise seating plan (A4 landscape print), USN lookup. |
| Student Portal | Seat cards with hall, room, row, column, seat; timetable; printable seat slip (own slips only). |

## 15. Allocation Algorithm

### 15.1 Design choices

- **Deterministic:** students sorted by USN, halls by code, seats by row/column.
- **Spread across halls:** round-robin assignment — consecutive USNs go to different halls.
- **Spacing:** inside a hall, "checkerboard" seats ((row + col) even) are used first, leaving gaps;
  a second exam in the same slot fills the gaps, producing alternating subjects.
- **Safe:** named lock + transaction + `SELECT … FOR UPDATE`; triggers re-validate every row.

### 15.2 Pseudocode

```
ALLOCATE(exam_id, hall_ids, reallocate, allow_partial):
    if not GET_LOCK('esa_seat_allocation', 10): return "busy, retry"
    BEGIN TRANSACTION
    exam ← SELECT … FROM examinations WHERE exam_id = ? FOR UPDATE
    if exam is null or exam.end ≤ exam.start: FAIL
    existing ← COUNT(seat_allocations WHERE exam_id)
    if existing > 0 and not reallocate: FAIL "confirm reallocation"
    students ← enrolled students ORDER BY usn
    if students empty: FAIL "no enrollments"
    if existing > 0: DELETE FROM seat_allocations WHERE exam_id        -- undone on rollback
    clashes ← students already seated in an overlapping exam
    eligible ← students − clashes
    halls ← active halls ∩ hall_ids ORDER BY hall_code
    free  ← active seats in halls NOT used by any overlapping exam
             ORDER BY hall, row, col FOR UPDATE
    for each hall h: queue[h] ← checkerboard(free[h]) ++ others(free[h])
    if |free| < |eligible| and not allow_partial: FAIL "insufficient capacity"
    i ← 0
    for s in eligible:                                -- round robin
        find next hall h starting at i with non-empty queue[h]
        if none: break
        assign s → pop(queue[h]); i ← next hall
    run_id ← INSERT allocation_runs(summary)
    bulk INSERT seat_allocations(exam, student, seat, run_id)   -- triggers validate
    COMMIT
    on any FAIL / SQL error: ROLLBACK; INSERT FAILED allocation_run
    finally RELEASE_LOCK
    return summary (enrolled, allocated, unallocated, halls used, clashes)
```

### 15.3 Worked example (sample data)

16 Nov 2026: DBMS (15 CSE, 09:30–12:30), SE (13 ISE, 09:30–12:30) and DSP (12 ECE, 10:30–13:30).
Allocating DBMS first over four halls gives LH101 A1 → 1XX23CS001, LH102 A1 → 1XX23CS002,
LH201 A1 → 1XX23CS003, SH01 A1 → 1XX23CS004, LH101 A3 → 1XX23CS005, … Allocating SE next skips
every seat DBMS holds and takes the free checkerboard seats; DSP, which *partially* overlaps both,
avoids both sets. 40 students, 0 shared seats.

## 16. SQL Query Demonstrations

`queries.sql` contains 19 queries, two transaction demos and six constraint-violation demos, all
verified against the schema. Highlights:

| # | Concept | Query |
|---|---|---|
| Q1–Q3 | Joins, scalar subquery, date/time functions | students, students by department, exam schedule |
| Q4–Q5 | Multi-table join via view | each student's seat; students in a hall for an exam |
| Q6 | LEFT JOIN anti-join | unallocated students |
| Q7 | Nested NOT EXISTS | exams with no free seat in their slot |
| Q8–Q10 | Aggregates, GROUP BY, HAVING | hall occupancy %, available seats, allocations by department |
| Q11 | Self-join | students with overlapping exams (expected empty) |
| Q12 | Subquery comparison | halls large enough for an exam |
| Q13 | LEFT JOIN + COALESCE | full timetable of a student |
| Q14 | View filter | exams with incomplete allocation |
| Q15 | GROUP_CONCAT | hall-wise seating report row by row |
| Q16–Q18 | Correlated subquery, NOT IN, audit | hall usage, unenrolled students, history |
| Q19 | EXPLAIN | composite index `idx_exam_schedule` used (range scan) |
| T1/T2 | ROLLBACK / COMMIT | department insert rolled back; hall + seats committed together |

Example (Q8, hall occupancy):

```sql
SELECT e.exam_date, TIME_FORMAT(e.start_time,'%H:%i') AS slot, h.hall_code,
       COUNT(sa.allocation_id) AS occupied, h.capacity,
       ROUND(100*COUNT(sa.allocation_id)/h.capacity,1) AS occupancy_pct
FROM seat_allocations sa
JOIN seats se ON se.seat_id = sa.seat_id
JOIN exam_halls h ON h.hall_id = se.hall_id
JOIN examinations e ON e.exam_id = sa.exam_id
GROUP BY e.exam_date, e.start_time, h.hall_id, h.hall_code, h.capacity;
```

## 17. Screenshots Checklist

Capture these after running the application (Windows: `Win + Shift + S`), save in a `screenshots/`
folder and insert them here:

1. Login page — Administrator tab and Student tab
2. Dashboard with charts (after allocating exams)
3. Students list with a filter applied; Add Student form showing a validation error
4. Departments and Subjects lists
5. Halls & Seats cards; seat map with the disabled seat D5 in LH201
6. Examination schedule (all exams with status badges)
7. Enrollments page for 23EC51 showing the "skipped due to overlap" warning when bulk-enrolling CSE
8. Seat Allocation page — hall picker and live capacity check
9. Allocation summary (success) and an insufficient-capacity failure (select only LH201 for 23HS51)
10. Allocation History showing SUCCESS, FAILED and CLEAR runs
11. Hall-wise seating plan for 23IS51 / LH101 showing alternating 23CS51 seats
12. Print preview of a seating plan (A4 landscape)
13. Student-wise report and the CSV opened in Excel
14. USN lookup result
15. Student portal on a phone-width window; student timetable; printed seat slip
16. MySQL Workbench: schema tree (tables, views, triggers, procedure) and output of a few queries
17. Constraint error in Workbench (e.g. C4 trigger message)

## 18. Test Cases and Expected Results

The full table of 37 automated test cases (login, unauthorized access, CRUD, duplicate/invalid USN,
hall capacity, successful/insufficient/partial allocation, rollback, repeated requests, empty
enrollment, overlap rules, concurrency, lookup, printing, CSV, empty database) is in
**`docs/testing.md`**. Summary of key cases:

| Test | Expected result |
|---|---|
| Valid admin login | Dashboard opens |
| Invalid login | Error message, no session |
| Duplicate USN | Rejected (UNIQUE) |
| Allocate 23CS51 | 15/15 seated, distinct seats |
| 23HS51 into LH201 only | FAILED, fully rolled back |
| Reallocation that fails | Previous allocations preserved |
| Enroll CSE student into overlapping 23EC51 | Trigger refuses |
| Two overlapping exams allocated concurrently | No shared seats |

## 19. Advantages and Limitations

**Advantages**
- Rules enforced by the database, not just the UI — impossible to corrupt via the app or SQL.
- One-click, reproducible, atomic allocation with an audit trail.
- Overlapping papers can share halls safely with alternating seating.
- Printable outputs generated from live data; students self-serve via the portal.
- Clean, responsive interface; works offline on a LAN (assets vendored).

**Limitations**
- Single-institution, single-admin-role design (no invigilator or HOD roles).
- Allocation ignores special needs (ground-floor seats, scribes) and department mixing quotas.
- Student login uses USN + a password hash; imported students receive individual temporary passwords and must change them at first login.
- Cross-row time rules rely on triggers + a global allocation lock rather than native exclusion constraints.
- Flask development server is not suitable for production.

## 20. Future Enhancements

- Invigilator duty allocation and attendance marking per hall.
- Constraint-based seating (mix departments, keep same-subject students apart diagonally too).
- Accessibility flags (ground floor, extra time, scribe rooms).
- Bulk import of students/enrollments from CSV/Excel; PDF generation server-side.
- E-mail/SMS seat notifications and QR codes on seat slips for verification.
- OTP-based student login and multiple admin roles with permissions.

## 21. Conclusion

The Exam Seat Allocation System shows how a well-designed relational database turns a messy
administrative chore into a reliable, auditable operation. Normalization removes redundancy;
keys, CHECK constraints, foreign keys and triggers guarantee that impossible seatings cannot be
stored; transactions and locking make allocation atomic even under concurrent use; and views and
indexed queries make reporting simple and fast. The resulting application is complete, tested
against a real MySQL server, and ready for demonstration.

## 22. References

1. R. Elmasri and S. B. Navathe, *Fundamentals of Database Systems*, 7th ed., Pearson.
2. A. Silberschatz, H. F. Korth and S. Sudarshan, *Database System Concepts*, 7th ed., McGraw-Hill.
3. MySQL 8.0 Reference Manual — CHECK Constraints, Triggers, Locking Functions (`GET_LOCK`),
   InnoDB Locking and Transaction Model. https://dev.mysql.com/doc/refman/8.0/en/
4. Flask Documentation (3.x). https://flask.palletsprojects.com/
5. Flask-WTF — CSRF Protection. https://flask-wtf.readthedocs.io/
6. MySQL Connector/Python Developer Guide. https://dev.mysql.com/doc/connector-python/en/
7. Bootstrap 5 Documentation. https://getbootstrap.com/docs/5.3/
8. OWASP Cheat Sheet Series — SQL Injection Prevention, CSRF Prevention, Password Storage.
