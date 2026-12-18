# Viva Questions & Answers — Exam Seat Allocation System

### Schema and keys

**1. Why is `usn` UNIQUE but not the primary key of `students`?**
USN is the natural key, so it is enforced with `UNIQUE` and a `CHECK` on its format. A surrogate
`student_id` is used as the PK because it is short, never changes and makes foreign keys cheap;
if a USN is corrected, no child rows need updating.

**2. Name the candidate keys of `seat_allocations`.**
`allocation_id` (chosen PK), `(exam_id, student_id)` and `(exam_id, seat_id)`. The two composite
keys enforce "one seat per student per exam" and "one student per seat per exam".

**3. Why is there a separate `seats` table instead of storing row/column in allocations?**
Seats are physical entities with their own attributes (label, active/broken). Storing them once
lets the DB guarantee a seat exists inside the hall's grid, lets a hall's capacity be validated,
and allows disabling a broken bench without touching allocations.

**4. What kind of entity is `seats`?**
Conceptually a weak entity — identified by its owner hall plus row and column. We add a surrogate
key `seat_id` and keep `(hall_id, row_no, col_no)` as a UNIQUE alternate key.

**5. How is hall capacity kept consistent?**
`capacity` is a **STORED generated column** `num_rows * num_cols`, so it can never disagree with the
grid. `sp_generate_seats` creates exactly that many seats; allocation only uses active seats, so a
hall can never be over-filled.

**6. Which relationship is many-to-many and how is it resolved?**
Students ↔ Examinations. It is resolved by the associative table `exam_enrollments` with
`UNIQUE(exam_id, student_id)`.

**7. How does the database stop allocating a student who is not enrolled?**
`seat_allocations` has a **composite foreign key** `(exam_id, student_id)` referencing
`exam_enrollments(exam_id, student_id)`. A non-enrolled pair violates referential integrity (error 1452).

### Normalization

**8. Show that the schema is in 1NF.**
Every column holds a single atomic value (no lists like "subjects = DBMS, CN"); each table has a
primary key; repeating groups such as a student's exams are moved into `exam_enrollments`.

**9. Why is it in 2NF?**
It is in 1NF and no non-key attribute depends on part of a composite key. Tables with composite
candidate keys (`exam_enrollments`, `seat_allocations`) store only attributes about the whole key
(`enrolled_at`, `allocated_at`, `run_id`).

**10. Why is it in 3NF?**
No transitive dependencies: department name lives only in `departments`, not in `students`;
subject name lives in `subjects`, not in `examinations`; hall details live in `exam_halls`, not in
`seats` or allocations. Every non-key attribute depends on "the key, the whole key and nothing but
the key".

**11. Is the generated `capacity` column a 3NF violation?**
It is derived data (`num_rows*num_cols`), but MySQL computes it automatically, so it cannot become
inconsistent. It is kept for readability and simpler queries; removing it would not lose information.

### Constraints and integrity

**12. List the types of constraints used.**
PRIMARY KEY, FOREIGN KEY (with RESTRICT, CASCADE, SET NULL), UNIQUE (single and composite),
NOT NULL, CHECK (USN format, semester 1–8, end_time > start_time, rows 1–26, credits 1–6…),
DEFAULT, generated column, and triggers for cross-row rules.

**13. Why can't "a student must not have overlapping exams" be a CHECK constraint?**
A CHECK can only look at the current row. Overlap needs to compare against *other rows* (other
enrollments joined with examinations). Hence the `BEFORE INSERT` trigger `trg_enroll_no_overlap`,
backed by transactional checks in the application.

**14. Explain the different ON DELETE actions you chose.**
`RESTRICT` for departments→students/subjects and students→enrollments (don't lose academic data
silently); `CASCADE` for halls→seats and exams→enrollments (children are meaningless without the
parent); `SET NULL` for admin→allocation_runs (keep history even if an admin account is removed).

**15. What does `SIGNAL SQLSTATE '45000'` do?**
It raises a user-defined error from a trigger/procedure, aborting the statement. The Flask app
recognises SQLSTATE 45000 and shows the trigger's message as a friendly alert.

### Joins, aggregates, subqueries, views

**16. Which query uses an anti-join and why?**
"Unallocated students": `exam_enrollments LEFT JOIN seat_allocations … WHERE sa.allocation_id IS NULL`.
The LEFT JOIN keeps every enrollment, and rows with no matching allocation are the unallocated ones.

**17. Give an example of GROUP BY with HAVING.**
Allocated students by department: `GROUP BY d.dept_id HAVING COUNT(*) > 0`. WHERE filters rows
before grouping; HAVING filters groups after aggregation.

**18. What is a correlated subquery in the project?**
In `v_exam_allocation_status`, `(SELECT COUNT(*) FROM seat_allocations sa WHERE sa.exam_id = e.exam_id)`
is evaluated per examination row — it references the outer query's `e.exam_id`.

**19. Why use views?**
`v_allocation_details` hides a 7-table join so reports, the seat slip and the student portal use one
simple `SELECT`. Views also give a stable interface if base tables change.

### Transactions and concurrency

**20. Describe the allocation transaction.**
`GET_LOCK` → `START TRANSACTION` → `SELECT … FOR UPDATE` on the exam → optional `DELETE` of old
allocations → read free seats `FOR UPDATE` → bulk `INSERT` → insert audit row → `COMMIT`.
Any error triggers `ROLLBACK`, so either all students are seated or nothing changes.

**21. Show ACID properties in your project.**
Atomicity: allocation is all-or-nothing (TC19/TC21). Consistency: constraints and triggers keep rules
true after commit. Isolation: InnoDB REPEATABLE READ + row locks + named lock. Durability: InnoDB redo log
persists committed allocations.

**22. Why is a MySQL named lock (`GET_LOCK`) needed in addition to row locks?**
Two *different* overlapping exams could each read the same seat as free (no row exists yet to lock)
and both insert it — a phantom problem across exams. Serialising every allocation with one named lock
removes that race. Allocations are rare admin operations, so serialising them costs nothing noticeable.

**23. How are duplicate allocation requests handled?**
(a) The submit button disables itself; (b) an exam that already has allocations is refused unless
"Confirm reallocation" is ticked; (c) the named lock serialises simultaneous requests; (d) UNIQUE
constraints reject any duplicate row that slips through.

**24. What happens if allocation fails half way?**
The whole transaction is rolled back — including the DELETE of previous allocations during a
reallocation — and a separate FAILED row is written to `allocation_runs` for the audit trail.

### Indexes

**25. Which indexes did you add and why?**
`idx_exam_schedule (exam_date, start_time, end_time)` for every overlap search (EXPLAIN shows a range
scan using it); `idx_alloc_seat` and `idx_alloc_student` for "is this seat/student busy" checks;
`idx_students_dept_sem` for bulk enrollment and filters; `idx_enroll_student` for timetables.
PK/UNIQUE constraints create their own indexes automatically.

**26. Why does a composite index's column order matter?**
A B-tree index on `(exam_date, start_time, end_time)` can be used for `exam_date = ?` alone or with
time conditions, but not for a query filtering only on `start_time` (leftmost-prefix rule).

### Allocation algorithm

**27. Explain your allocation algorithm briefly.**
Students are sorted by USN. Free seats per selected hall are ordered "checkerboard first"
((row+col) even), then the rest. Students are dealt round-robin across halls, so consecutive USNs sit
in different halls and neighbours in a hall are not adjacent. Same inputs + same DB state ⇒ same output.

**28. Why "checkerboard first"?**
It leaves an empty seat between candidates of the same exam. When a second exam shares the hall at the
same time, it naturally fills the gaps, giving alternating subjects — a standard anti-malpractice layout.

**29. What is the time complexity?**
O(S + N) after sorting, where S = free seats and N = students; the SQL queries use the indexes above.
Sorting by USN is done by MySQL (`ORDER BY usn`, using the unique index).

**30. How do you detect overlapping time slots?**
Two intervals on the same date overlap iff `start1 < end2 AND end1 > start2`. Back-to-back exams
(12:30 end, 12:30 start) do not overlap; partially overlapping ones (09:30–12:30 vs 10:30–13:30) do.

### Security

**31. How are passwords stored?**
As salted PBKDF2-SHA256 hashes generated by Werkzeug (`generate_password_hash`) — never plain text.
`check_password_hash` verifies at login.

**32. How is SQL injection prevented?**
Every query uses parameter placeholders (`%s`) passed separately to `cursor.execute`. The only
dynamic SQL is the *number* of placeholders in an IN-list, never user values.

**33. What is CSRF and how is it handled?**
Cross-Site Request Forgery tricks a logged-in browser into submitting a form. Flask-WTF's
`CSRFProtect` requires a secret per-session token in every POST form; requests without it get HTTP 400.
