-- =====================================================================
--  EXAM SEAT ALLOCATION SYSTEM  -  Sample data
--  Run AFTER schema.sql.  All names, USNs, e-mails and phones are FICTIONAL.
--  No seat allocations are seeded: run allocation from the app (or see
--  queries.sql) so every allocation passes the business-rule triggers.
-- =====================================================================
USE exam_seat_allocation;

START TRANSACTION;

-- ---------- Departments ----------
INSERT INTO departments (dept_code, dept_name, hod_name) VALUES
('CSE', 'Computer Science and Engineering',            'Dr. R. Narayan'),
('ISE', 'Information Science and Engineering',         'Dr. S. Lakshmi'),
('ECE', 'Electronics and Communication Engineering',   'Dr. M. Prakash'),
('BSH', 'Basic Sciences and Humanities',               'Dr. K. Anitha');

SET @cse = (SELECT dept_id FROM departments WHERE dept_code = 'CSE');
SET @ise = (SELECT dept_id FROM departments WHERE dept_code = 'ISE');
SET @ece = (SELECT dept_id FROM departments WHERE dept_code = 'ECE');
SET @bsh = (SELECT dept_id FROM departments WHERE dept_code = 'BSH');

-- ---------- Students (40, all semester 5) ----------
-- Student portal demo login = USN + password (1XX23CS001 / Student@123).
INSERT INTO students (usn, full_name, dept_id, semester, date_of_birth, email, phone) VALUES
('1XX23CS001', 'Aarav Menon', @cse, 5, '2005-11-28', '1xx23cs001@students.example.edu', '9261973069'),
('1XX23CS002', 'Diya Kulkarni', @cse, 5, '2006-02-09', '1xx23cs002@students.example.edu', '9798935572'),
('1XX23CS003', 'Rohan Shetty', @cse, 5, '2005-02-19', '1xx23cs003@students.example.edu', '9177777868'),
('1XX23CS004', 'Ananya Rao', @cse, 5, '2006-07-03', '1xx23cs004@students.example.edu', '9201071364'),
('1XX23CS005', 'Karthik Iyer', @cse, 5, '2006-01-10', '1xx23cs005@students.example.edu', '9725763863'),
('1XX23CS006', 'Meera Nair', @cse, 5, '2005-03-01', '1xx23cs006@students.example.edu', '9644854973'),
('1XX23CS007', 'Vikram Hegde', @cse, 5, '2005-08-08', '1xx23cs007@students.example.edu', '9140260662'),
('1XX23CS008', 'Sneha Patil', @cse, 5, '2005-03-30', '1xx23cs008@students.example.edu', '9565623510'),
('1XX23CS009', 'Arjun Bhat', @cse, 5, '2006-03-05', '1xx23cs009@students.example.edu', '9175006691'),
('1XX23CS010', 'Ishita Gowda', @cse, 5, '2005-09-04', '1xx23cs010@students.example.edu', '9197402358'),
('1XX23CS011', 'Nikhil Joshi', @cse, 5, '2006-07-19', '1xx23cs011@students.example.edu', '9555824009'),
('1XX23CS012', 'Pooja Reddy', @cse, 5, '2005-03-02', '1xx23cs012@students.example.edu', '9987825707'),
('1XX23CS013', 'Siddharth Das', @cse, 5, '2006-08-03', '1xx23cs013@students.example.edu', '9232931336'),
('1XX23CS014', 'Tanvi Kamath', @cse, 5, '2005-08-17', '1xx23cs014@students.example.edu', '9777129422'),
('1XX23CS015', 'Yash Prabhu', @cse, 5, '2006-08-20', '1xx23cs015@students.example.edu', '9166423868'),
('1XX23IS001', 'Aditi Srinivas', @ise, 5, '2006-08-14', '1xx23is001@students.example.edu', '9728720317'),
('1XX23IS002', 'Bharath Kumar', @ise, 5, '2006-02-11', '1xx23is002@students.example.edu', '9153246119'),
('1XX23IS003', 'Chaitra Murthy', @ise, 5, '2005-08-15', '1xx23is003@students.example.edu', '9150017772'),
('1XX23IS004', 'Darshan Naik', @ise, 5, '2006-07-25', '1xx23is004@students.example.edu', '9242995371'),
('1XX23IS005', 'Esha Pai', @ise, 5, '2005-10-24', '1xx23is005@students.example.edu', '9550047120'),
('1XX23IS006', 'Farhan Ali', @ise, 5, '2005-05-28', '1xx23is006@students.example.edu', '9680557051'),
('1XX23IS007', 'Gayathri Raman', @ise, 5, '2005-05-01', '1xx23is007@students.example.edu', '9713013910'),
('1XX23IS008', 'Harsha Vardhan', @ise, 5, '2005-11-12', '1xx23is008@students.example.edu', '9701571670'),
('1XX23IS009', 'Isha Acharya', @ise, 5, '2005-07-05', '1xx23is009@students.example.edu', '9210655224'),
('1XX23IS010', 'Jayanth Gowda', @ise, 5, '2006-08-19', '1xx23is010@students.example.edu', '9713326042'),
('1XX23IS011', 'Kavya Shenoy', @ise, 5, '2005-07-12', '1xx23is011@students.example.edu', '9499858816'),
('1XX23IS012', 'Lokesh Rao', @ise, 5, '2005-04-10', '1xx23is012@students.example.edu', '9688136138'),
('1XX23IS013', 'Mahima Jain', @ise, 5, '2005-03-06', '1xx23is013@students.example.edu', '9705985840'),
('1XX23EC001', 'Naveen Pillai', @ece, 5, '2005-03-03', '1xx23ec001@students.example.edu', '9764656492'),
('1XX23EC002', 'Ojas Mehta', @ece, 5, '2005-07-30', '1xx23ec002@students.example.edu', '9633021001'),
('1XX23EC003', 'Pallavi Desai', @ece, 5, '2006-06-29', '1xx23ec003@students.example.edu', '9559123743'),
('1XX23EC004', 'Rahul Krishnan', @ece, 5, '2005-11-18', '1xx23ec004@students.example.edu', '9599936196'),
('1XX23EC005', 'Sahana Bhatt', @ece, 5, '2006-08-23', '1xx23ec005@students.example.edu', '9586603020'),
('1XX23EC006', 'Tejas Kini', @ece, 5, '2006-01-06', '1xx23ec006@students.example.edu', '9421872363'),
('1XX23EC007', 'Uma Shankar', @ece, 5, '2005-09-12', '1xx23ec007@students.example.edu', '9952958473'),
('1XX23EC008', 'Varun Shastry', @ece, 5, '2005-07-04', '1xx23ec008@students.example.edu', '9850539557'),
('1XX23EC009', 'Wafa Khan', @ece, 5, '2005-09-07', '1xx23ec009@students.example.edu', '9187891151'),
('1XX23EC010', 'Yamini Hegde', @ece, 5, '2006-08-12', '1xx23ec010@students.example.edu', '9422390037'),
('1XX23EC011', 'Zubin Thomas', @ece, 5, '2006-06-22', '1xx23ec011@students.example.edu', '9631627137'),
('1XX23EC012', 'Akshata Rao', @ece, 5, '2005-12-18', '1xx23ec012@students.example.edu', '9883235912');

-- Development-only password for the seeded sample student accounts: Student@123.
UPDATE students SET password_hash = 'pbkdf2:sha256:1000000$SampleStudentSalt123$LxYK6R+FvOJFvxasFISGhjDGE0QHWBbiq1sZzNajznM',
    must_change_password = FALSE;

-- ---------- Subjects ----------
INSERT INTO subjects (subject_code, subject_name, dept_id, semester, credits) VALUES
('23CS51', 'Database Management Systems',     @cse, 5, 4),
('23CS52', 'Computer Networks',               @cse, 5, 4),
('23IS51', 'Software Engineering',            @ise, 5, 3),
('23IS52', 'Web Technologies',                @ise, 5, 3),
('23EC51', 'Digital Signal Processing',       @ece, 5, 4),
('23EC52', 'VLSI Design',                     @ece, 5, 4),
('23HS51', 'Environmental Studies',           @bsh, 5, 1);

-- ---------- Examination halls (capacity = rows x cols, generated) ----------
INSERT INTO exam_halls (hall_code, hall_name, building, room_number, floor_no, num_rows, num_cols) VALUES
('LH101', 'Lecture Hall 101',  'Academic Block A', '101', 1, 5, 6),   -- 30
('LH102', 'Lecture Hall 102',  'Academic Block A', '102', 1, 5, 6),   -- 30
('LH201', 'Lecture Hall 201',  'Academic Block A', '201', 2, 4, 5),   -- 20
('SH01',  'Seminar Hall 1',    'Academic Block B', 'G01', 0, 3, 8);   -- 24

-- Physical seats via stored procedure (row-major, labels A1, A2 ... )
CALL sp_generate_seats((SELECT hall_id FROM exam_halls WHERE hall_code = 'LH101'));
CALL sp_generate_seats((SELECT hall_id FROM exam_halls WHERE hall_code = 'LH102'));
CALL sp_generate_seats((SELECT hall_id FROM exam_halls WHERE hall_code = 'LH201'));
CALL sp_generate_seats((SELECT hall_id FROM exam_halls WHERE hall_code = 'SH01'));

-- One broken bench (demonstrates "available" < "physical" capacity)
UPDATE seats s JOIN exam_halls h ON h.hall_id = s.hall_id
   SET s.is_active = FALSE
 WHERE h.hall_code = 'LH201' AND s.seat_label = 'D5';

-- ---------- Examinations (Nov 2026, SEE) ----------
-- 16 Nov: three papers; DSP starts at 10:30 and PARTIALLY overlaps the 09:30 papers.
INSERT INTO examinations (subject_id, exam_name, exam_type, academic_year, exam_date, start_time, end_time)
SELECT subject_id, CONCAT('SEE Nov 2026 - ', subject_name), 'SEE', '2026-27', d, st, et
FROM (
    SELECT '23CS51' code, DATE '2026-11-16' d, TIME '09:30:00' st, TIME '12:30:00' et UNION ALL
    SELECT '23IS51',      DATE '2026-11-16',   TIME '09:30:00',    TIME '12:30:00'    UNION ALL
    SELECT '23EC51',      DATE '2026-11-16',   TIME '10:30:00',    TIME '13:30:00'    UNION ALL
    SELECT '23HS51',      DATE '2026-11-18',   TIME '14:00:00',    TIME '17:00:00'    UNION ALL
    SELECT '23CS52',      DATE '2026-11-20',   TIME '09:30:00',    TIME '12:30:00'    UNION ALL
    SELECT '23EC52',      DATE '2026-11-20',   TIME '14:00:00',    TIME '17:00:00'
) x
JOIN subjects s ON s.subject_code = x.code
ORDER BY d, st, code;

-- ---------- Enrollments ----------
-- Department papers: every semester-5 student of the subject's department.
INSERT INTO exam_enrollments (exam_id, student_id)
SELECT e.exam_id, st.student_id
FROM examinations e
JOIN subjects sub ON sub.subject_id = e.subject_id
JOIN students st  ON st.dept_id = sub.dept_id AND st.semester = sub.semester
WHERE sub.subject_code IN ('23CS51', '23IS51', '23EC51', '23CS52');

-- Common paper: Environmental Studies for ALL 40 students.
INSERT INTO exam_enrollments (exam_id, student_id)
SELECT e.exam_id, st.student_id
FROM examinations e
JOIN subjects sub ON sub.subject_id = e.subject_id
CROSS JOIN students st
WHERE sub.subject_code = '23HS51';

-- VLSI Design (23EC52) is intentionally left WITHOUT enrollments
-- to demonstrate the "empty enrollment list" case.

-- ---------- Administrator (DEVELOPMENT credentials) ----------
-- username: admin    password: Admin@123   (Werkzeug PBKDF2-SHA256 hash)
-- must_change_password = TRUE  ->  app shows a banner until it is changed.
INSERT INTO admin_users (username, password_hash, full_name, must_change_password) VALUES
('admin',
 'pbkdf2:sha256:1000000$eKkjMZ1lnJUWwVa5$9fb42851017af96764e025795191480ebb6d90545c1314df9d323b89934aec74',
 'Exam Cell Administrator', TRUE);

COMMIT;

-- Quick sanity check
SELECT 'departments' AS tbl, COUNT(*) AS n FROM departments UNION ALL
SELECT 'students',   COUNT(*) FROM students   UNION ALL
SELECT 'subjects',   COUNT(*) FROM subjects   UNION ALL
SELECT 'exam_halls', COUNT(*) FROM exam_halls UNION ALL
SELECT 'seats',      COUNT(*) FROM seats      UNION ALL
SELECT 'examinations', COUNT(*) FROM examinations UNION ALL
SELECT 'exam_enrollments', COUNT(*) FROM exam_enrollments;
