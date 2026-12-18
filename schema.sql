-- =====================================================================
--  EXAM SEAT ALLOCATION SYSTEM  -  Database Schema (MySQL 8.0.16+)
--  Run this file FIRST, then seed.sql, then (optionally) queries.sql.
--
--  Workbench: File > Open SQL Script > schema.sql > Execute (lightning).
--  CLI      : mysql -u root -p < schema.sql
--
--  WARNING: drops and recreates the database `exam_seat_allocation`.
-- =====================================================================

DROP DATABASE IF EXISTS exam_seat_allocation;
CREATE DATABASE exam_seat_allocation
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_0900_ai_ci;
USE exam_seat_allocation;

-- ---------------------------------------------------------------------
-- 1. departments
-- ---------------------------------------------------------------------
CREATE TABLE departments (
    dept_id      INT UNSIGNED  NOT NULL AUTO_INCREMENT,
    dept_code    VARCHAR(10)   NOT NULL,
    dept_name    VARCHAR(100)  NOT NULL,
    hod_name     VARCHAR(100)  NULL,
    created_at   TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT pk_departments      PRIMARY KEY (dept_id),
    CONSTRAINT uq_departments_code UNIQUE (dept_code),
    CONSTRAINT uq_departments_name UNIQUE (dept_name),
    CONSTRAINT ck_departments_code CHECK (dept_code REGEXP '^[A-Z]{2,10}$')
) ENGINE = InnoDB;

-- ---------------------------------------------------------------------
-- 2. students   (USN = University Seat Number, natural unique key)
-- ---------------------------------------------------------------------
CREATE TABLE students (
    student_id     INT UNSIGNED  NOT NULL AUTO_INCREMENT,
    usn            VARCHAR(12)   NOT NULL,
    full_name      VARCHAR(100)  NOT NULL,
    dept_id        INT UNSIGNED  NOT NULL,
    semester       TINYINT UNSIGNED NOT NULL,
    section        CHAR(1)       NULL,
    date_of_birth  DATE          NULL,
    password_hash  VARCHAR(255)  NULL,
    must_change_password BOOLEAN NOT NULL DEFAULT TRUE,
    email          VARCHAR(120)  NULL,
    phone          VARCHAR(15)   NULL,
    created_at     TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at     TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT pk_students        PRIMARY KEY (student_id),
    CONSTRAINT uq_students_usn    UNIQUE (usn),
    CONSTRAINT uq_students_email  UNIQUE (email),
    CONSTRAINT fk_students_dept   FOREIGN KEY (dept_id)
        REFERENCES departments (dept_id) ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT ck_students_usn    CHECK (usn REGEXP '^[1-4][A-Z]{2}[0-9]{2}[A-Z]{2,3}[0-9]{3}$'),
    CONSTRAINT ck_students_sem    CHECK (semester BETWEEN 1 AND 8),
    CONSTRAINT ck_students_phone  CHECK (phone IS NULL OR phone REGEXP '^[0-9+ -]{7,15}$')
) ENGINE = InnoDB;

CREATE INDEX idx_students_dept_sem ON students (dept_id, semester);
CREATE INDEX idx_students_name     ON students (full_name);

-- ---------------------------------------------------------------------
-- 3. subjects
-- ---------------------------------------------------------------------
CREATE TABLE subjects (
    subject_id    INT UNSIGNED  NOT NULL AUTO_INCREMENT,
    subject_code  VARCHAR(12)   NOT NULL,
    subject_name  VARCHAR(120)  NOT NULL,
    dept_id       INT UNSIGNED  NOT NULL,
    semester      TINYINT UNSIGNED NOT NULL,
    credits       TINYINT UNSIGNED NOT NULL DEFAULT 3,
    CONSTRAINT pk_subjects       PRIMARY KEY (subject_id),
    CONSTRAINT uq_subjects_code  UNIQUE (subject_code),
    CONSTRAINT fk_subjects_dept  FOREIGN KEY (dept_id)
        REFERENCES departments (dept_id) ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT ck_subjects_sem     CHECK (semester BETWEEN 1 AND 8),
    CONSTRAINT ck_subjects_credits CHECK (credits BETWEEN 1 AND 6)
) ENGINE = InnoDB;

-- ---------------------------------------------------------------------
-- 4. examinations   (one sitting of one subject)
-- ---------------------------------------------------------------------
CREATE TABLE examinations (
    exam_id        INT UNSIGNED  NOT NULL AUTO_INCREMENT,
    subject_id     INT UNSIGNED  NOT NULL,
    exam_name      VARCHAR(150)  NOT NULL,
    exam_type      ENUM('CIE','SEE','MAKEUP') NOT NULL DEFAULT 'SEE',
    academic_year  CHAR(7)       NOT NULL,           -- e.g. 2026-27
    exam_date      DATE          NOT NULL,
    start_time     TIME          NOT NULL,
    end_time       TIME          NOT NULL,
    created_at     TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT pk_examinations      PRIMARY KEY (exam_id),
    CONSTRAINT uq_exam_subject_slot UNIQUE (subject_id, exam_date, start_time),
    CONSTRAINT fk_exam_subject      FOREIGN KEY (subject_id)
        REFERENCES subjects (subject_id) ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT ck_exam_times        CHECK (end_time > start_time),
    CONSTRAINT ck_exam_acad_year    CHECK (academic_year REGEXP '^[0-9]{4}-[0-9]{2}$')
) ENGINE = InnoDB;

-- Composite index used by every time-overlap lookup
CREATE INDEX idx_exam_schedule ON examinations (exam_date, start_time, end_time);

-- ---------------------------------------------------------------------
-- 5. exam_halls   (capacity is DERIVED from the physical grid)
-- ---------------------------------------------------------------------
CREATE TABLE exam_halls (
    hall_id      INT UNSIGNED  NOT NULL AUTO_INCREMENT,
    hall_code    VARCHAR(12)   NOT NULL,
    hall_name    VARCHAR(100)  NOT NULL,
    building     VARCHAR(60)   NOT NULL,
    room_number  VARCHAR(12)   NOT NULL,
    floor_no     TINYINT       NOT NULL DEFAULT 0,
    num_rows     TINYINT UNSIGNED NOT NULL,
    num_cols     TINYINT UNSIGNED NOT NULL,
    capacity     SMALLINT UNSIGNED AS (num_rows * num_cols) STORED,
    is_active    BOOLEAN       NOT NULL DEFAULT TRUE,
    CONSTRAINT pk_exam_halls       PRIMARY KEY (hall_id),
    CONSTRAINT uq_halls_code       UNIQUE (hall_code),
    CONSTRAINT uq_halls_room       UNIQUE (building, room_number),
    CONSTRAINT ck_halls_rows       CHECK (num_rows BETWEEN 1 AND 26),
    CONSTRAINT ck_halls_cols       CHECK (num_cols BETWEEN 1 AND 20),
    CONSTRAINT ck_halls_floor      CHECK (floor_no BETWEEN -2 AND 20)
) ENGINE = InnoDB;

-- ---------------------------------------------------------------------
-- 6. seats   (one row per physical bench position)
-- ---------------------------------------------------------------------
CREATE TABLE seats (
    seat_id     INT UNSIGNED  NOT NULL AUTO_INCREMENT,
    hall_id     INT UNSIGNED  NOT NULL,
    row_no      TINYINT UNSIGNED NOT NULL,
    col_no      TINYINT UNSIGNED NOT NULL,
    seat_no     SMALLINT UNSIGNED NOT NULL,      -- 1..capacity, row-major
    seat_label  VARCHAR(6)    NOT NULL,          -- e.g. A1, C12
    is_active   BOOLEAN       NOT NULL DEFAULT TRUE,  -- FALSE = broken bench
    CONSTRAINT pk_seats            PRIMARY KEY (seat_id),
    CONSTRAINT uq_seats_position   UNIQUE (hall_id, row_no, col_no),
    CONSTRAINT uq_seats_number     UNIQUE (hall_id, seat_no),
    CONSTRAINT uq_seats_label      UNIQUE (hall_id, seat_label),
    CONSTRAINT fk_seats_hall       FOREIGN KEY (hall_id)
        REFERENCES exam_halls (hall_id) ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT ck_seats_row        CHECK (row_no BETWEEN 1 AND 26),
    CONSTRAINT ck_seats_col        CHECK (col_no BETWEEN 1 AND 20)
) ENGINE = InnoDB;

-- ---------------------------------------------------------------------
-- 7. exam_enrollments   (M:N students <-> examinations)
-- ---------------------------------------------------------------------
CREATE TABLE exam_enrollments (
    enrollment_id  INT UNSIGNED NOT NULL AUTO_INCREMENT,
    exam_id        INT UNSIGNED NOT NULL,
    student_id     INT UNSIGNED NOT NULL,
    enrolled_at    TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT pk_exam_enrollments PRIMARY KEY (enrollment_id),
    CONSTRAINT uq_enrollment       UNIQUE (exam_id, student_id),
    CONSTRAINT fk_enroll_exam      FOREIGN KEY (exam_id)
        REFERENCES examinations (exam_id) ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT fk_enroll_student   FOREIGN KEY (student_id)
        REFERENCES students (student_id) ON UPDATE CASCADE ON DELETE RESTRICT
) ENGINE = InnoDB;

CREATE INDEX idx_enroll_student ON exam_enrollments (student_id);

-- ---------------------------------------------------------------------
-- 8. admin_users
-- ---------------------------------------------------------------------
CREATE TABLE admin_users (
    admin_id              INT UNSIGNED NOT NULL AUTO_INCREMENT,
    username              VARCHAR(50)  NOT NULL,
    password_hash         VARCHAR(255) NOT NULL,
    full_name             VARCHAR(100) NOT NULL,
    must_change_password  BOOLEAN      NOT NULL DEFAULT TRUE,
    last_login            DATETIME     NULL,
    created_at            TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT pk_admin_users      PRIMARY KEY (admin_id),
    CONSTRAINT uq_admin_username   UNIQUE (username),
    CONSTRAINT ck_admin_username   CHECK (username REGEXP '^[a-zA-Z0-9_.]{3,50}$')
) ENGINE = InnoDB;

-- ---------------------------------------------------------------------
-- 9. allocation_runs   (audit/history of every allocation attempt)
-- ---------------------------------------------------------------------
CREATE TABLE allocation_runs (
    run_id             INT UNSIGNED NOT NULL AUTO_INCREMENT,
    exam_id            INT UNSIGNED NOT NULL,
    admin_id           INT UNSIGNED NULL,
    action             ENUM('ALLOCATE','REALLOCATE','CLEAR') NOT NULL,
    status             ENUM('SUCCESS','PARTIAL','FAILED')    NOT NULL,
    enrolled_count     SMALLINT UNSIGNED NOT NULL DEFAULT 0,
    allocated_count    SMALLINT UNSIGNED NOT NULL DEFAULT 0,
    unallocated_count  SMALLINT UNSIGNED NOT NULL DEFAULT 0,
    halls_used         VARCHAR(255) NULL,
    message            VARCHAR(500) NULL,
    run_at             TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT pk_allocation_runs PRIMARY KEY (run_id),
    CONSTRAINT fk_runs_exam   FOREIGN KEY (exam_id)
        REFERENCES examinations (exam_id) ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT fk_runs_admin  FOREIGN KEY (admin_id)
        REFERENCES admin_users (admin_id) ON UPDATE CASCADE ON DELETE SET NULL
) ENGINE = InnoDB;

CREATE INDEX idx_runs_exam_time ON allocation_runs (exam_id, run_at);

-- ---------------------------------------------------------------------
-- 10. seat_allocations   (ternary: student x examination x seat)
-- ---------------------------------------------------------------------
CREATE TABLE seat_allocations (
    allocation_id  INT UNSIGNED NOT NULL AUTO_INCREMENT,
    exam_id        INT UNSIGNED NOT NULL,
    student_id     INT UNSIGNED NOT NULL,
    seat_id        INT UNSIGNED NOT NULL,
    run_id         INT UNSIGNED NULL,
    allocated_at   TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT pk_seat_allocations   PRIMARY KEY (allocation_id),
    -- Rule: at most one seat per student per examination
    CONSTRAINT uq_alloc_exam_student UNIQUE (exam_id, student_id),
    -- Rule: a seat cannot hold two students in the same examination
    CONSTRAINT uq_alloc_exam_seat    UNIQUE (exam_id, seat_id),
    -- Rule: only ENROLLED students can be allocated (composite FK)
    CONSTRAINT fk_alloc_enrollment   FOREIGN KEY (exam_id, student_id)
        REFERENCES exam_enrollments (exam_id, student_id) ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT fk_alloc_exam         FOREIGN KEY (exam_id)
        REFERENCES examinations (exam_id) ON UPDATE CASCADE ON DELETE CASCADE,
    CONSTRAINT fk_alloc_student      FOREIGN KEY (student_id)
        REFERENCES students (student_id) ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_alloc_seat         FOREIGN KEY (seat_id)
        REFERENCES seats (seat_id) ON UPDATE CASCADE ON DELETE RESTRICT,
    CONSTRAINT fk_alloc_run          FOREIGN KEY (run_id)
        REFERENCES allocation_runs (run_id) ON UPDATE CASCADE ON DELETE SET NULL
) ENGINE = InnoDB;

CREATE INDEX idx_alloc_seat    ON seat_allocations (seat_id);
CREATE INDEX idx_alloc_student ON seat_allocations (student_id);

-- =====================================================================
--  TRIGGERS  - business rules that need data from OTHER rows/tables,
--  which CHECK constraints cannot express.
-- =====================================================================
DELIMITER $$

-- A student may not be enrolled in two time-overlapping examinations.
CREATE TRIGGER trg_enroll_no_overlap
BEFORE INSERT ON exam_enrollments
FOR EACH ROW
BEGIN
    IF EXISTS (
        SELECT 1
        FROM exam_enrollments ee
        JOIN examinations e_old ON e_old.exam_id = ee.exam_id
        JOIN examinations e_new ON e_new.exam_id = NEW.exam_id
        WHERE ee.student_id   = NEW.student_id
          AND ee.exam_id     <> NEW.exam_id
          AND e_old.exam_date = e_new.exam_date
          AND e_old.start_time < e_new.end_time
          AND e_old.end_time   > e_new.start_time
    ) THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Student is already enrolled in an examination that overlaps this time slot.';
    END IF;
END$$

-- Seat allocation guards (enrollment itself is enforced by the composite FK).
CREATE TRIGGER trg_alloc_validate
BEFORE INSERT ON seat_allocations
FOR EACH ROW
BEGIN
    DECLARE v_date  DATE;
    DECLARE v_start TIME;
    DECLARE v_end   TIME;

    SELECT exam_date, start_time, end_time
      INTO v_date, v_start, v_end
      FROM examinations WHERE exam_id = NEW.exam_id;

    IF (SELECT s.is_active AND h.is_active
          FROM seats s JOIN exam_halls h ON h.hall_id = s.hall_id
         WHERE s.seat_id = NEW.seat_id) = FALSE THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Seat or hall is inactive and cannot be allocated.';
    END IF;

    -- Same physical seat used by another overlapping examination?
    IF EXISTS (
        SELECT 1 FROM seat_allocations sa
        JOIN examinations e ON e.exam_id = sa.exam_id
        WHERE sa.seat_id  = NEW.seat_id
          AND sa.exam_id <> NEW.exam_id
          AND e.exam_date = v_date
          AND e.start_time < v_end
          AND e.end_time   > v_start
    ) THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Seat is already occupied by an overlapping examination.';
    END IF;

    -- Same student seated in another overlapping examination?
    IF EXISTS (
        SELECT 1 FROM seat_allocations sa
        JOIN examinations e ON e.exam_id = sa.exam_id
        WHERE sa.student_id = NEW.student_id
          AND sa.exam_id   <> NEW.exam_id
          AND e.exam_date   = v_date
          AND e.start_time  < v_end
          AND e.end_time    > v_start
    ) THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Student already has a seat in an overlapping examination.';
    END IF;
END$$

-- Allocations are immutable: reallocation = DELETE + INSERT in one transaction.
CREATE TRIGGER trg_alloc_no_update
BEFORE UPDATE ON seat_allocations
FOR EACH ROW
BEGIN
    IF NEW.exam_id <> OLD.exam_id OR NEW.student_id <> OLD.student_id
       OR NEW.seat_id <> OLD.seat_id THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Allocations cannot be edited in place; use reallocation.';
    END IF;
END$$

-- Rescheduling an examination must not create clashes.
CREATE TRIGGER trg_exam_reschedule
BEFORE UPDATE ON examinations
FOR EACH ROW
BEGIN
    IF NEW.exam_date <> OLD.exam_date OR NEW.start_time <> OLD.start_time
       OR NEW.end_time <> OLD.end_time THEN

        IF EXISTS (SELECT 1 FROM seat_allocations WHERE exam_id = OLD.exam_id) THEN
            SIGNAL SQLSTATE '45000'
                SET MESSAGE_TEXT = 'Clear seat allocations before rescheduling this examination.';
        END IF;

        IF EXISTS (
            SELECT 1
            FROM exam_enrollments me
            JOIN exam_enrollments other ON other.student_id = me.student_id
                                       AND other.exam_id   <> me.exam_id
            JOIN examinations e ON e.exam_id = other.exam_id
            WHERE me.exam_id   = OLD.exam_id
              AND e.exam_date  = NEW.exam_date
              AND e.start_time < NEW.end_time
              AND e.end_time   > NEW.start_time
        ) THEN
            SIGNAL SQLSTATE '45000'
                SET MESSAGE_TEXT = 'New time slot clashes with another examination of an enrolled student.';
        END IF;
    END IF;
END$$

-- Disabling a seat that holds an allocation is refused.
CREATE TRIGGER trg_seat_deactivate
BEFORE UPDATE ON seats
FOR EACH ROW
BEGIN
    IF OLD.is_active = TRUE AND NEW.is_active = FALSE
       AND EXISTS (SELECT 1 FROM seat_allocations WHERE seat_id = OLD.seat_id) THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Seat has allocations; clear them before disabling the seat.';
    END IF;
END$$

-- =====================================================================
--  STORED PROCEDURE - generate physical seats from a hall's grid
-- =====================================================================
CREATE PROCEDURE sp_generate_seats(IN p_hall_id INT UNSIGNED)
BEGIN
    DECLARE v_rows TINYINT UNSIGNED;
    DECLARE v_cols TINYINT UNSIGNED;
    DECLARE r TINYINT UNSIGNED DEFAULT 1;
    DECLARE c TINYINT UNSIGNED;

    SELECT num_rows, num_cols INTO v_rows, v_cols
      FROM exam_halls WHERE hall_id = p_hall_id;

    IF v_rows IS NULL THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Hall not found.';
    END IF;

    IF EXISTS (SELECT 1 FROM seats WHERE hall_id = p_hall_id) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Seats already exist for this hall.';
    END IF;

    WHILE r <= v_rows DO
        SET c = 1;
        WHILE c <= v_cols DO
            INSERT INTO seats (hall_id, row_no, col_no, seat_no, seat_label)
            VALUES (p_hall_id, r, c, (r - 1) * v_cols + c, CONCAT(CHAR(64 + r), c));
            SET c = c + 1;
        END WHILE;
        SET r = r + 1;
    END WHILE;
END$$

DELIMITER ;

-- =====================================================================
--  VIEWS
-- =====================================================================

-- Full, human-readable allocation record (used by reports & student portal)
CREATE VIEW v_allocation_details AS
SELECT sa.allocation_id,
       e.exam_id, e.exam_name, e.exam_type, e.academic_year,
       e.exam_date, e.start_time, e.end_time,
       sub.subject_code, sub.subject_name,
       st.student_id, st.usn, st.full_name, st.semester,
       d.dept_code, d.dept_name,
       h.hall_id, h.hall_code, h.hall_name, h.building, h.room_number,
       s.seat_id, s.row_no, s.col_no, s.seat_no, s.seat_label,
       sa.allocated_at
FROM seat_allocations sa
JOIN examinations e ON e.exam_id     = sa.exam_id
JOIN subjects   sub ON sub.subject_id = e.subject_id
JOIN students    st ON st.student_id = sa.student_id
JOIN departments  d ON d.dept_id     = st.dept_id
JOIN seats        s ON s.seat_id     = sa.seat_id
JOIN exam_halls   h ON h.hall_id     = s.hall_id;

-- Per-exam enrolment vs allocation status
CREATE VIEW v_exam_allocation_status AS
SELECT e.exam_id, e.exam_name, e.exam_type, e.exam_date, e.start_time, e.end_time,
       sub.subject_code, sub.subject_name,
       (SELECT COUNT(*) FROM exam_enrollments ee WHERE ee.exam_id = e.exam_id) AS enrolled,
       (SELECT COUNT(*) FROM seat_allocations sa WHERE sa.exam_id = e.exam_id) AS allocated,
       CASE
         WHEN (SELECT COUNT(*) FROM exam_enrollments ee WHERE ee.exam_id = e.exam_id) = 0
              THEN 'NO ENROLLMENTS'
         WHEN (SELECT COUNT(*) FROM seat_allocations sa WHERE sa.exam_id = e.exam_id) = 0
              THEN 'PENDING'
         WHEN (SELECT COUNT(*) FROM seat_allocations sa WHERE sa.exam_id = e.exam_id)
            < (SELECT COUNT(*) FROM exam_enrollments ee WHERE ee.exam_id = e.exam_id)
              THEN 'PARTIAL'
         ELSE 'COMPLETE'
       END AS allocation_status
FROM examinations e
JOIN subjects sub ON sub.subject_id = e.subject_id;

-- Static hall inventory: total, active and disabled seats
CREATE VIEW v_hall_inventory AS
SELECT h.hall_id, h.hall_code, h.hall_name, h.building, h.room_number,
       h.num_rows, h.num_cols, h.capacity, h.is_active,
       COUNT(s.seat_id)                      AS seats_generated,
       COALESCE(SUM(s.is_active), 0)         AS active_seats,
       COUNT(s.seat_id) - COALESCE(SUM(s.is_active), 0) AS disabled_seats
FROM exam_halls h
LEFT JOIN seats s ON s.hall_id = h.hall_id
GROUP BY h.hall_id, h.hall_code, h.hall_name, h.building, h.room_number,
         h.num_rows, h.num_cols, h.capacity, h.is_active;
