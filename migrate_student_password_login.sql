-- Run once against exam_seat_allocation after taking a database backup.
-- This preserves existing student rows and relationships.
USE exam_seat_allocation;

ALTER TABLE students
    MODIFY COLUMN date_of_birth DATE NULL,
    ADD COLUMN section CHAR(1) NULL AFTER semester,
    ADD COLUMN password_hash VARCHAR(255) NULL AFTER date_of_birth,
    ADD COLUMN must_change_password BOOLEAN NOT NULL DEFAULT TRUE AFTER password_hash;

-- Verify the new columns:
DESCRIBE students;
