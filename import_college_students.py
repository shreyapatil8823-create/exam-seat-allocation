"""Import registered semester-5 students from the college Excel workbook.

Usage:
    python import_college_students.py "data/V Sem Student List.xlsx"

The script skips rows marked Not Registered, assigns CSE/semester 5,
keeps each sheet's section, and creates individual temporary passwords.
A private CSV containing the generated credentials is written to the project
folder. Students must change their temporary password on first login.
"""
import argparse
import csv
import os
import re
import secrets
import string
from datetime import datetime
from pathlib import Path

import mysql.connector
from openpyxl import load_workbook
from werkzeug.security import generate_password_hash

from config import Config

USN_RE = re.compile(r"^[1-4][A-Z]{2}[0-9]{2}[A-Z]{2,3}[0-9]{3}$")


def temporary_password():
    alphabet = string.ascii_letters + string.digits
    chars = [secrets.choice(string.ascii_uppercase),
             secrets.choice(string.ascii_lowercase),
             secrets.choice(string.digits)]
    chars += [secrets.choice(alphabet) for _ in range(9)]
    secrets.SystemRandom().shuffle(chars)
    return "".join(chars)


def read_students(path):
    workbook = load_workbook(path, data_only=True, read_only=True)
    records = []
    seen = set()
    for sheet_name in workbook.sheetnames:
        match = re.search(r"([A-D])$", sheet_name.strip(), re.I)
        if not match:
            continue
        section = match.group(1).upper()
        sheet = workbook[sheet_name]
        for row in sheet.iter_rows(values_only=True):
            values = list(row)
            usn = next((str(v).strip().upper() for v in values
                        if isinstance(v, str) and USN_RE.match(v.strip().upper())), None)
            if not usn:
                continue
            name = None
            for value in values:
                if isinstance(value, str) and value.strip().upper() != usn:
                    candidate = re.sub(r"\s+", " ", value).strip()
                    if candidate and candidate.lower() != "not registered" and not USN_RE.match(candidate.upper()):
                        name = candidate
                        break
            status = str(values[3]).strip().lower() if len(values) > 3 and values[3] is not None else ""
            if "not registered" in status:
                continue
            if not name:
                raise ValueError(f"No student name found for {usn} in sheet {sheet_name}.")
            if usn in seen:
                raise ValueError(f"Duplicate USN found in workbook: {usn}")
            seen.add(usn)
            records.append({"usn": usn, "full_name": name, "section": section})
    workbook.close()
    if not records:
        raise ValueError("No student records were found. Check the workbook and sheet names.")
    return records


def ensure_columns(cursor):
    cursor.execute("SELECT COLUMN_NAME FROM information_schema.COLUMNS "
                   "WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'students'", (Config.DB_NAME,))
    existing = {row[0] for row in cursor.fetchall()}
    alters = []
    if "section" not in existing:
        alters.append("ADD COLUMN section CHAR(1) NULL AFTER semester")
    if "password_hash" not in existing:
        alters.append("ADD COLUMN password_hash VARCHAR(255) NULL AFTER date_of_birth")
    if "must_change_password" not in existing:
        alters.append("ADD COLUMN must_change_password BOOLEAN NOT NULL DEFAULT TRUE AFTER password_hash")
    if alters:
        cursor.execute("ALTER TABLE students " + ", ".join(alters))
    cursor.execute("ALTER TABLE students MODIFY COLUMN date_of_birth DATE NULL")


def main():
    parser = argparse.ArgumentParser(description="Import the college V-semester student list.")
    parser.add_argument("workbook", nargs="?", default="data/V Sem Student List.xlsx")
    args = parser.parse_args()
    workbook_path = Path(args.workbook)
    if not workbook_path.exists():
        raise SystemExit(f"Workbook not found: {workbook_path.resolve()}")

    records = read_students(workbook_path)
    # Schema migration needs ALTER permission, so use the DB admin account
    # configured for init_db.py rather than the restricted Flask app account.
    admin_user = os.getenv("DB_ADMIN_USER", "root")
    admin_password = os.getenv("DB_ADMIN_PASSWORD", "")
    conn = mysql.connector.connect(host=Config.DB_HOST, port=Config.DB_PORT,
                                   user=admin_user, password=admin_password,
                                   database=Config.DB_NAME, charset="utf8mb4")
    credentials = []
    try:
        cursor = conn.cursor()
        ensure_columns(cursor)
        cursor.execute("SELECT dept_id FROM departments WHERE dept_code = 'CSE'")
        dept = cursor.fetchone()
        if not dept:
            raise RuntimeError("CSE department was not found. Add it before importing students.")
        cse_id = dept[0]

        for student in records:
            cursor.execute("SELECT student_id, password_hash FROM students WHERE usn = %s",
                           (student["usn"],))
            existing = cursor.fetchone()
            if existing:
                cursor.execute("UPDATE students SET full_name=%s, dept_id=%s, semester=5, section=%s "
                               "WHERE student_id=%s",
                               (student["full_name"], cse_id, student["section"], existing[0]))
            else:
                cursor.execute("INSERT INTO students (usn, full_name, dept_id, semester, section, date_of_birth) "
                               "VALUES (%s, %s, %s, 5, %s, NULL)",
                               (student["usn"], student["full_name"], cse_id, student["section"]))

        # Give every student without a password a unique temporary password.
        cursor.execute("SELECT student_id, usn, full_name FROM students WHERE password_hash IS NULL")
        for student_id, usn, full_name in cursor.fetchall():
            temp = temporary_password()
            cursor.execute("UPDATE students SET password_hash=%s, must_change_password=TRUE "
                           "WHERE student_id=%s",
                           (generate_password_hash(temp, method="pbkdf2:sha256"), student_id))
            credentials.append((usn, full_name, temp))
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

    if credentials:
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output = Path(f"student_initial_credentials_{stamp}.csv")
        with output.open("w", newline="", encoding="utf-8-sig") as handle:
            writer = csv.writer(handle)
            writer.writerow(["USN", "Student Name", "Temporary Password"])
            writer.writerows(credentials)
        try:
            output.chmod(0o600)
        except OSError:
            pass
        print(f"Imported/updated {len(records)} registered students (semester 5, CSE).")
        print(f"Created temporary passwords for {len(credentials)} student accounts.")
        print(f"PRIVATE credentials file: {output.resolve()}")
        print("Keep this CSV private and distribute each student's password securely.")
    else:
        print(f"Updated {len(records)} registered students. No new passwords were generated.")
        print("Existing password hashes were preserved. Keep the original credentials CSV.")

    print("Import complete. Verify using: SELECT COUNT(*) FROM students WHERE usn LIKE '1JB%' AND semester=5 AND dept_id=" + str(cse_id) + ";")


if __name__ == "__main__":
    main()
