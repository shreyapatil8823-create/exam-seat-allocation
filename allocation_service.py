"""Automatic seat allocation.

Algorithm (deterministic for the same database state and inputs):

 1. Acquire the MySQL named lock `esa_seat_allocation` -> serialises every
    allocation in the whole system (protects cross-exam seat checks).
 2. START TRANSACTION; lock the examination row (SELECT ... FOR UPDATE).
 3. Refuse to overwrite existing allocations unless `reallocate=True`;
    when reallocating, DELETE the old rows inside the same transaction.
 4. Fetch enrolled students ORDER BY usn.
 5. Skip students already seated in a time-overlapping examination.
 6. Fetch free seats in the chosen halls: active seats NOT used by any
    overlapping examination, ordered by hall_code, row, column.
    Inside every hall, "checkerboard" seats ((row + col) even) come first so
    that neighbours are left empty; when two papers share a hall at the same
    time the second paper fills the gaps -> alternate subjects side by side.
 7. If free seats < students and `allow_partial` is False -> ROLLBACK.
 8. Round-robin: consecutive USNs go to different halls.
 9. Bulk INSERT, write an allocation_runs record, COMMIT.
10. Any error -> ROLLBACK, then log a FAILED run in its own transaction.

Triggers in schema.sql re-check every inserted row (defence in depth).
"""
from collections import deque
from dataclasses import dataclass, field

import mysql.connector
from flask import current_app

from db import friendly_error, get_db, placeholders

LOCK_NAME = "esa_seat_allocation"

# Re-usable predicate: exam e2 overlaps (:date, :start, :end) and is not :exam_id
OVERLAP = ("e2.exam_date = %s AND e2.start_time < %s AND e2.end_time > %s "
           "AND e2.exam_id <> %s")


class AllocationError(Exception):
    pass


@dataclass
class AllocationResult:
    ok: bool
    status: str                      # SUCCESS | PARTIAL | FAILED
    message: str
    exam_id: int = 0
    enrolled: int = 0
    allocated: int = 0
    unallocated: int = 0
    conflicts: list = field(default_factory=list)   # USNs skipped for clashes
    halls_used: dict = field(default_factory=dict)  # hall_code -> count
    run_id: int = None


def _order_hall_seats(seats):
    """Checkerboard seats first, then the rest; both row-major."""
    primary = [s for s in seats if (s["row_no"] + s["col_no"]) % 2 == 0]
    secondary = [s for s in seats if (s["row_no"] + s["col_no"]) % 2 == 1]
    return primary + secondary


def _assign_round_robin(students, hall_queues):
    """hall_queues: list of (hall_code, deque_of_seats). Returns list of (student, seat, hall_code)."""
    pairs, idx, n = [], 0, len(hall_queues)
    for st in students:
        for step in range(n):
            code, q = hall_queues[(idx + step) % n]
            if q:
                pairs.append((st, q.popleft(), code))
                idx = (idx + step + 1) % n
                break
        else:
            break  # every hall exhausted
    return pairs


def _log_failed_run(exam_id, admin_id, action, message, enrolled=0):
    """Failed attempts are rolled back, so they are recorded separately."""
    conn = get_db()
    try:
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO allocation_runs (exam_id, admin_id, action, status, enrolled_count, "
            "allocated_count, unallocated_count, message) "
            "SELECT exam_id, %s, %s, 'FAILED', %s, 0, %s, %s FROM examinations WHERE exam_id = %s",
            (admin_id, action, enrolled, enrolled, message[:500], exam_id))
        cur.close()
    except mysql.connector.Error as err:
        current_app.logger.warning("Could not log failed allocation run: %s", err)


def allocate_exam(exam_id, admin_id, hall_ids=None, reallocate=False, allow_partial=False):
    conn = get_db()
    cur = conn.cursor(dictionary=True)
    action = "REALLOCATE" if reallocate else "ALLOCATE"
    enrolled_count = 0

    cur.execute("SELECT GET_LOCK(%s, %s) AS got",
                (LOCK_NAME, current_app.config["ALLOCATION_LOCK_TIMEOUT"]))
    if cur.fetchone()["got"] != 1:
        cur.close()
        return AllocationResult(False, "FAILED", "Another allocation is in progress. "
                                "Please retry in a few seconds.", exam_id)
    try:
        conn.start_transaction()

        # 1. Validate examination (row lock prevents concurrent edits/deletes)
        cur.execute("SELECT e.exam_id, e.exam_name, e.exam_date, e.start_time, e.end_time "
                    "FROM examinations e WHERE e.exam_id = %s FOR UPDATE", (exam_id,))
        exam = cur.fetchone()
        if not exam:
            raise AllocationError("Examination not found.")
        if exam["end_time"] <= exam["start_time"]:
            raise AllocationError("Examination schedule is invalid (end time before start time).")
        ov = (exam["exam_date"], exam["end_time"], exam["start_time"], exam_id)

        # 2. Existing allocations: never overwrite silently
        cur.execute("SELECT COUNT(*) AS n FROM seat_allocations WHERE exam_id = %s", (exam_id,))
        existing = cur.fetchone()["n"]
        if existing and not reallocate:
            raise AllocationError(
                f"This examination already has {existing} allocations. "
                "Tick 'Confirm reallocation' to replace them.")

        # 3. Enrolled students, deterministic order
        cur.execute("SELECT st.student_id, st.usn FROM exam_enrollments ee "
                    "JOIN students st ON st.student_id = ee.student_id "
                    "WHERE ee.exam_id = %s ORDER BY st.usn", (exam_id,))
        students = cur.fetchall()
        enrolled_count = len(students)
        if not students:
            raise AllocationError("No students are enrolled in this examination.")

        if existing:
            cur.execute("DELETE FROM seat_allocations WHERE exam_id = %s", (exam_id,))

        # 4. Students already seated in an overlapping examination
        cur.execute("SELECT DISTINCT st.usn FROM seat_allocations sa "
                    "JOIN examinations e2 ON e2.exam_id = sa.exam_id "
                    "JOIN exam_enrollments ee ON ee.student_id = sa.student_id AND ee.exam_id = %s "
                    "JOIN students st ON st.student_id = sa.student_id "
                    "WHERE " + OVERLAP, (exam_id,) + ov)
        conflicts = sorted(r["usn"] for r in cur.fetchall())
        eligible = [s for s in students if s["usn"] not in set(conflicts)]
        if not eligible:
            raise AllocationError("Every enrolled student is already seated in an overlapping examination.")

        # 5. Candidate halls
        if hall_ids:
            cur.execute("SELECT hall_id, hall_code FROM exam_halls WHERE is_active = TRUE "
                        f"AND hall_id IN ({placeholders(len(hall_ids))}) ORDER BY hall_code",
                        tuple(hall_ids))
        else:
            cur.execute("SELECT hall_id, hall_code FROM exam_halls WHERE is_active = TRUE "
                        "ORDER BY hall_code")
        halls = cur.fetchall()
        if not halls:
            raise AllocationError("No active examination halls were selected.")

        # 6. Free seats (active, not used by an overlapping exam) - locked for update
        hall_id_list = tuple(h["hall_id"] for h in halls)
        cur.execute(
            "SELECT s.seat_id, s.hall_id, s.row_no, s.col_no FROM seats s "
            f"WHERE s.hall_id IN ({placeholders(len(hall_id_list))}) AND s.is_active = TRUE "
            "AND NOT EXISTS (SELECT 1 FROM seat_allocations sa "
            "                JOIN examinations e2 ON e2.exam_id = sa.exam_id "
            "                WHERE sa.seat_id = s.seat_id AND " + OVERLAP + ") "
            "ORDER BY s.hall_id, s.row_no, s.col_no FOR UPDATE",
            hall_id_list + ov)
        free = cur.fetchall()
        by_hall = {h["hall_id"]: [] for h in halls}
        for s in free:
            by_hall[s["hall_id"]].append(s)
        queues = [(h["hall_code"], deque(_order_hall_seats(by_hall[h["hall_id"]])))
                  for h in halls if by_hall[h["hall_id"]]]
        total_free = len(free)

        if total_free == 0:
            raise AllocationError("Selected halls have no free seats during this time slot.")
        if total_free < len(eligible) and not allow_partial:
            raise AllocationError(
                f"Insufficient capacity: {len(eligible)} students need seats but only "
                f"{total_free} seats are free in the selected halls. Nothing was saved. "
                "Select more halls or tick 'Allow partial allocation'.")

        # 7. Assign + persist
        pairs = _assign_round_robin(eligible, queues)
        halls_used = {}
        for _, _, code in pairs:
            halls_used[code] = halls_used.get(code, 0) + 1
        allocated = len(pairs)
        unallocated = enrolled_count - allocated
        status = "SUCCESS" if unallocated == 0 else "PARTIAL"
        halls_text = ", ".join(f"{c} ({n})" for c, n in sorted(halls_used.items()))
        message = f"Allocated {allocated} of {enrolled_count} students."
        if conflicts:
            message += f" {len(conflicts)} skipped due to clashes."

        cur.execute(
            "INSERT INTO allocation_runs (exam_id, admin_id, action, status, enrolled_count, "
            "allocated_count, unallocated_count, halls_used, message) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
            (exam_id, admin_id, action, status, enrolled_count, allocated, unallocated,
             halls_text[:255], message))
        run_id = cur.lastrowid
        cur.executemany(
            "INSERT INTO seat_allocations (exam_id, student_id, seat_id, run_id) "
            "VALUES (%s, %s, %s, %s)",
            [(exam_id, st["student_id"], seat["seat_id"], run_id) for st, seat, _ in pairs])

        conn.commit()
        return AllocationResult(True, status, message, exam_id, enrolled_count, allocated,
                                unallocated, conflicts, halls_used, run_id)

    except AllocationError as err:
        conn.rollback()
        _log_failed_run(exam_id, admin_id, action, str(err), enrolled_count)
        return AllocationResult(False, "FAILED", str(err), exam_id, enrolled_count, 0,
                                enrolled_count)
    except mysql.connector.Error as err:
        conn.rollback()
        msg = friendly_error(err)
        current_app.logger.exception("Allocation failed for exam %s", exam_id)
        _log_failed_run(exam_id, admin_id, action, msg, enrolled_count)
        return AllocationResult(False, "FAILED", msg, exam_id, enrolled_count, 0, enrolled_count)
    finally:
        try:
            cur.execute("SELECT RELEASE_LOCK(%s) AS r", (LOCK_NAME,))
            cur.fetchall()
        finally:
            cur.close()


def clear_allocations(exam_id, admin_id):
    """Delete all allocations of one exam atomically and log the action."""
    conn = get_db()
    cur = conn.cursor(dictionary=True)
    cur.execute("SELECT GET_LOCK(%s, %s) AS got",
                (LOCK_NAME, current_app.config["ALLOCATION_LOCK_TIMEOUT"]))
    if cur.fetchone()["got"] != 1:
        cur.close()
        return False, "Another allocation is in progress. Please retry."
    try:
        conn.start_transaction()
        cur.execute("SELECT exam_id FROM examinations WHERE exam_id = %s FOR UPDATE", (exam_id,))
        if not cur.fetchone():
            conn.rollback()
            return False, "Examination not found."
        cur.execute("SELECT COUNT(*) AS n FROM exam_enrollments WHERE exam_id = %s", (exam_id,))
        enrolled = cur.fetchone()["n"]
        cur.execute("DELETE FROM seat_allocations WHERE exam_id = %s", (exam_id,))
        removed = cur.rowcount
        cur.execute(
            "INSERT INTO allocation_runs (exam_id, admin_id, action, status, enrolled_count, "
            "allocated_count, unallocated_count, message) VALUES (%s, %s, 'CLEAR', 'SUCCESS', "
            "%s, 0, %s, %s)",
            (exam_id, admin_id, enrolled, enrolled, f"Cleared {removed} allocations."))
        conn.commit()
        return True, f"Cleared {removed} allocations."
    except mysql.connector.Error as err:
        conn.rollback()
        return False, friendly_error(err)
    finally:
        try:
            cur.execute("SELECT RELEASE_LOCK(%s) AS r", (LOCK_NAME,))
            cur.fetchall()
        finally:
            cur.close()
