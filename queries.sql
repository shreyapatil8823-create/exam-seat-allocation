-- =====================================================================
--  EXAM SEAT ALLOCATION SYSTEM  -  Demonstration queries (MySQL 8)
--
--  Run AFTER schema.sql + seed.sql AND after allocating seats in the app
--  (Seat Allocation page -> allocate 23CS51, 23IS51, 23EC51, 23HS51, 23CS52).
--  Without allocations, queries 4, 5, 8, 10, 15 return empty results.
--
--  Each query is independent - in Workbench place the cursor inside one
--  and press Ctrl+Enter to run just that statement.
-- =====================================================================
USE exam_seat_allocation;

-- Q1. List all students (JOIN for department name)
SELECT st.usn, st.full_name, d.dept_code, st.semester, st.email
FROM students st
JOIN departments d ON d.dept_id = st.dept_id
ORDER BY st.usn;

-- Q2. List students of one department (parameter: CSE)
SELECT st.usn, st.full_name, st.semester
FROM students st
WHERE st.dept_id = (SELECT dept_id FROM departments WHERE dept_code = 'CSE')   -- scalar subquery
ORDER BY st.usn;

-- Q3. Examination schedule with subject and offering department
SELECT e.exam_id, e.exam_date, DAYNAME(e.exam_date) AS day,
       TIME_FORMAT(e.start_time, '%h:%i %p') AS starts,
       TIME_FORMAT(e.end_time,   '%h:%i %p') AS ends,
       s.subject_code, s.subject_name, d.dept_code, e.exam_type
FROM examinations e
JOIN subjects s    ON s.subject_id = e.subject_id
JOIN departments d ON d.dept_id    = s.dept_id
ORDER BY e.exam_date, e.start_time;

-- Q4. Each student's seat allocation (6-table join through the view)
SELECT usn, full_name, subject_code, exam_date, hall_code, room_number,
       row_no, col_no, seat_label
FROM v_allocation_details
ORDER BY usn, exam_date, start_time;

-- Q5. Students in a particular hall for a particular examination (LH101, 23HS51)
SELECT v.seat_label, v.row_no, v.col_no, v.usn, v.full_name, v.dept_code
FROM v_allocation_details v
WHERE v.hall_code = 'LH101' AND v.subject_code = '23HS51'
ORDER BY v.row_no, v.col_no;

-- Q6. Unallocated students for an examination (LEFT JOIN ... IS NULL anti-join)
SELECT st.usn, st.full_name
FROM exam_enrollments ee
JOIN students st ON st.student_id = ee.student_id
LEFT JOIN seat_allocations sa ON sa.exam_id = ee.exam_id AND sa.student_id = ee.student_id
WHERE ee.exam_id = (SELECT e.exam_id FROM examinations e JOIN subjects s ON s.subject_id = e.subject_id
                    WHERE s.subject_code = '23EC52')
  AND sa.allocation_id IS NULL;

-- Q7. Examinations with NO free seat left in the whole institution for their slot
--     (free = active seat in an active hall not used by any overlapping exam).
SELECT e.exam_id, s.subject_code, e.exam_date, e.start_time, e.end_time
FROM examinations e
JOIN subjects s ON s.subject_id = e.subject_id
WHERE NOT EXISTS (
    SELECT 1 FROM seats se
    JOIN exam_halls h ON h.hall_id = se.hall_id
    WHERE se.is_active = TRUE AND h.is_active = TRUE
      AND NOT EXISTS (
          SELECT 1 FROM seat_allocations sa
          JOIN examinations e2 ON e2.exam_id = sa.exam_id
          WHERE sa.seat_id = se.seat_id
            AND e2.exam_date = e.exam_date
            AND e2.start_time < e.end_time AND e2.end_time > e.start_time));
-- (Empty with the sample data: every slot still has spare seats.)

-- Q8. Hall occupancy per examination session (GROUP BY + aggregate %)
SELECT e.exam_date, TIME_FORMAT(e.start_time, '%H:%i') AS slot, h.hall_code,
       COUNT(sa.allocation_id)                          AS occupied,
       h.capacity,
       ROUND(100 * COUNT(sa.allocation_id) / h.capacity, 1) AS occupancy_pct
FROM seat_allocations sa
JOIN seats se       ON se.seat_id = sa.seat_id
JOIN exam_halls h   ON h.hall_id  = se.hall_id
JOIN examinations e ON e.exam_id  = sa.exam_id
GROUP BY e.exam_date, e.start_time, h.hall_id, h.hall_code, h.capacity
ORDER BY e.exam_date, e.start_time, h.hall_code;

-- Q9. Available (active) seats per hall, with disabled benches (view + GROUP BY)
SELECT hall_code, hall_name, capacity, active_seats, disabled_seats
FROM v_hall_inventory
ORDER BY hall_code;

-- Q10. Allocated students by department (GROUP BY ... HAVING)
SELECT d.dept_code, COUNT(*) AS seats_allotted, COUNT(DISTINCT sa.student_id) AS students
FROM seat_allocations sa
JOIN students st   ON st.student_id = sa.student_id
JOIN departments d ON d.dept_id     = st.dept_id
GROUP BY d.dept_id, d.dept_code
HAVING COUNT(*) > 0
ORDER BY seats_allotted DESC;

-- Q11. Students with overlapping examinations (self-join on enrollments).
--      Should return ZERO rows: trg_enroll_no_overlap prevents it.
SELECT st.usn, s1.subject_code AS exam_a, s2.subject_code AS exam_b, e1.exam_date
FROM exam_enrollments a
JOIN exam_enrollments b ON b.student_id = a.student_id AND b.exam_id > a.exam_id
JOIN examinations e1 ON e1.exam_id = a.exam_id
JOIN examinations e2 ON e2.exam_id = b.exam_id
JOIN subjects s1 ON s1.subject_id = e1.subject_id
JOIN subjects s2 ON s2.subject_id = e2.subject_id
JOIN students st ON st.student_id = a.student_id
WHERE e1.exam_date = e2.exam_date
  AND e1.start_time < e2.end_time AND e1.end_time > e2.start_time;

-- Q12. Halls that alone can seat every student of an examination (23HS51 = 40)
SELECT v.hall_code, v.active_seats
FROM v_hall_inventory v
WHERE v.is_active = TRUE
  AND v.active_seats >= (SELECT COUNT(*) FROM exam_enrollments ee
                         JOIN examinations e ON e.exam_id = ee.exam_id
                         JOIN subjects s ON s.subject_id = e.subject_id
                         WHERE s.subject_code = '23CS51');
-- Try '23HS51' too: no single hall fits 40, which is why allocation spans halls.

-- Q13. Complete timetable of one student (LEFT JOIN keeps unallocated papers)
SELECT e.exam_date, DAYNAME(e.exam_date) AS day,
       TIME_FORMAT(e.start_time, '%h:%i %p') AS starts,
       s.subject_code, s.subject_name,
       COALESCE(v.hall_code, 'PENDING') AS hall, v.seat_label
FROM students st
JOIN exam_enrollments ee ON ee.student_id = st.student_id
JOIN examinations e      ON e.exam_id     = ee.exam_id
JOIN subjects s          ON s.subject_id  = e.subject_id
LEFT JOIN v_allocation_details v ON v.exam_id = ee.exam_id AND v.student_id = st.student_id
WHERE st.usn = '1XX23CS001'
ORDER BY e.exam_date, e.start_time;

-- Q14. Examinations whose allocation is not complete (view filter)
SELECT subject_code, exam_date, enrolled, allocated, enrolled - allocated AS pending,
       allocation_status
FROM v_exam_allocation_status
WHERE allocation_status <> 'COMPLETE'
ORDER BY exam_date;

-- Q15. Hall-wise seating report: one line per row of benches (GROUP_CONCAT)
SELECT v.hall_code, v.row_no,
       GROUP_CONCAT(CONCAT(v.seat_label, ':', v.usn) ORDER BY v.col_no SEPARATOR '  ') AS seats
FROM v_allocation_details v
WHERE v.subject_code = '23HS51'
GROUP BY v.hall_code, v.row_no
ORDER BY v.hall_code, v.row_no;

-- Q16. Top halls by total usage across all exams (correlated subquery)
SELECT h.hall_code,
       (SELECT COUNT(*) FROM seat_allocations sa JOIN seats se ON se.seat_id = sa.seat_id
         WHERE se.hall_id = h.hall_id) AS total_allocations
FROM exam_halls h
ORDER BY total_allocations DESC;

-- Q17. Students NOT enrolled in any examination (NOT IN subquery)
SELECT usn, full_name FROM students
WHERE student_id NOT IN (SELECT student_id FROM exam_enrollments);

-- Q18. Allocation audit trail (history table)
SELECT r.run_id, s.subject_code, r.action, r.status, r.allocated_count, r.enrolled_count,
       r.halls_used, r.run_at
FROM allocation_runs r
JOIN examinations e ON e.exam_id = r.exam_id
JOIN subjects s ON s.subject_id = e.subject_id
ORDER BY r.run_id DESC;

-- Q19. Index usage: EXPLAIN shows idx_exam_schedule driving the overlap search
EXPLAIN
SELECT exam_id FROM examinations
WHERE exam_date = '2026-11-16' AND start_time < '12:30:00' AND end_time > '09:30:00';

-- =====================================================================
--  TRANSACTION DEMONSTRATIONS
-- =====================================================================

-- T1. ROLLBACK: a failing statement inside a transaction undoes earlier work.
START TRANSACTION;
  INSERT INTO departments (dept_code, dept_name) VALUES ('MECH', 'Mechanical Engineering');
  SELECT COUNT(*) AS depts_inside_txn FROM departments;      -- 5
ROLLBACK;
SELECT COUNT(*) AS depts_after_rollback FROM departments;    -- back to 4

-- T2. COMMIT: two related inserts succeed together (new hall + its seats).
START TRANSACTION;
  INSERT INTO exam_halls (hall_code, hall_name, building, room_number, floor_no, num_rows, num_cols)
  VALUES ('DEMO1', 'Demo Hall', 'Academic Block C', 'C10', 1, 2, 3);
  CALL sp_generate_seats(LAST_INSERT_ID());
COMMIT;
SELECT h.hall_code, h.capacity, COUNT(s.seat_id) AS seats
FROM exam_halls h JOIN seats s ON s.hall_id = h.hall_id
WHERE h.hall_code = 'DEMO1' GROUP BY h.hall_id, h.hall_code, h.capacity;
-- Clean up the demo hall (CASCADE removes its seats):
DELETE FROM exam_halls WHERE hall_code = 'DEMO1';

-- =====================================================================
--  CONSTRAINT DEMONSTRATIONS  (each statement is EXPECTED to fail)
--  Uncomment one at a time to show the error message in the viva.
-- =====================================================================
-- C1. CHECK constraint: invalid USN format          -> Error 3819
-- INSERT INTO students (usn, full_name, dept_id, semester, date_of_birth)
-- VALUES ('ABC', 'Bad Usn', 1, 5, '2005-01-01');

-- C2. UNIQUE: duplicate USN                          -> Error 1062
-- INSERT INTO students (usn, full_name, dept_id, semester, date_of_birth)
-- VALUES ('1XX23CS001', 'Duplicate', 1, 5, '2005-01-01');

-- C3. FOREIGN KEY RESTRICT: delete a department in use -> Error 1451
-- DELETE FROM departments WHERE dept_code = 'CSE';

-- C4. Trigger: enroll a CSE student into the overlapping DSP exam -> Error 1644
-- INSERT INTO exam_enrollments (exam_id, student_id)
-- SELECT e.exam_id, st.student_id FROM examinations e JOIN subjects s ON s.subject_id = e.subject_id,
--        students st WHERE s.subject_code = '23EC51' AND st.usn = '1XX23CS001';

-- C5. Composite FK: allocate a student who is not enrolled -> Error 1452
-- INSERT INTO seat_allocations (exam_id, student_id, seat_id)
-- SELECT e.exam_id, st.student_id, 1 FROM examinations e JOIN subjects s ON s.subject_id = e.subject_id,
--        students st WHERE s.subject_code = '23CS52' AND st.usn = '1XX23EC001';

-- C6. CHECK: exam ending before it starts            -> Error 3819
-- INSERT INTO examinations (subject_id, exam_name, academic_year, exam_date, start_time, end_time)
-- VALUES (1, 'Bad', '2026-27', '2026-12-01', '12:00', '10:00');
