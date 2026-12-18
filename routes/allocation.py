"""Seat allocation, allocation history, reports, hall seating plans, USN lookup."""
import csv
import io
from datetime import date

from flask import (Blueprint, Response, abort, flash, redirect, render_template, request,
                   session, url_for)

from allocation_service import allocate_exam, clear_allocations
from auth import admin_required
from db import query_all, query_one
from validators import normalize_usn, time_to_str

from .common import OVERLAP_E2, departments, exam_options, int_arg, overlap_params

bp = Blueprint("allocation", __name__, url_prefix="/admin")


def _exam(exam_id):
    return query_one("SELECT * FROM v_exam_allocation_status WHERE exam_id = %s", (exam_id,))


def _halls_for_slot(exam):
    """Every active hall with free seats for this exam's slot (seats used by OTHER
    overlapping exams are not free) and seats already used by this exam."""
    return query_all("""
        SELECT h.hall_id, h.hall_code, h.hall_name, h.room_number, h.capacity,
               COALESCE(SUM(s.is_active), 0) AS active_seats,
               COALESCE(SUM(s.is_active AND NOT EXISTS (
                   SELECT 1 FROM seat_allocations sa JOIN examinations e2 ON e2.exam_id = sa.exam_id
                   WHERE sa.seat_id = s.seat_id AND """ + OVERLAP_E2 + """)), 0) AS free_seats,
               (SELECT COUNT(*) FROM seat_allocations sa2 JOIN seats s2 ON s2.seat_id = sa2.seat_id
                 WHERE sa2.exam_id = %s AND s2.hall_id = h.hall_id) AS this_exam
        FROM exam_halls h JOIN seats s ON s.hall_id = h.hall_id
        WHERE h.is_active = TRUE
        GROUP BY h.hall_id, h.hall_code, h.hall_name, h.room_number, h.capacity
        ORDER BY h.hall_code
    """, overlap_params(exam) + (exam["exam_id"],))


@bp.route("/allocation")
@admin_required
def allocation():
    exam_id = int_arg("exam_id")
    exam = _exam(exam_id) if exam_id else None
    halls = _halls_for_slot(exam) if exam else []
    statuses = query_all("SELECT * FROM v_exam_allocation_status ORDER BY exam_date, start_time")
    result = session.pop("last_allocation", None)
    if result and exam and result.get("exam_id") != exam["exam_id"]:
        result = None
    return render_template("allocation.html", exam=exam, halls=halls, statuses=statuses,
                           result=result)


@bp.route("/allocation/<int:exam_id>/run", methods=["POST"])
@admin_required
def run(exam_id):
    hall_ids = []
    for raw in request.form.getlist("hall_ids"):
        try:
            hall_ids.append(int(raw))
        except ValueError:
            continue
    if not hall_ids:
        flash("Select at least one hall.", "danger")
        return redirect(url_for("allocation.allocation", exam_id=exam_id))
    result = allocate_exam(
        exam_id, session["admin_id"], hall_ids=sorted(set(hall_ids)),
        reallocate=bool(request.form.get("confirm_reallocate")),
        allow_partial=bool(request.form.get("allow_partial")))
    session["last_allocation"] = {
        "exam_id": exam_id, "ok": result.ok, "status": result.status,
        "message": result.message, "enrolled": result.enrolled,
        "allocated": result.allocated, "unallocated": result.unallocated,
        "conflicts": result.conflicts[:50], "halls_used": result.halls_used,
    }
    category = {"SUCCESS": "success", "PARTIAL": "warning"}.get(result.status, "danger")
    flash(("Allocation completed: " if result.ok else "Allocation failed and was rolled back: ")
          + result.message, category)
    return redirect(url_for("allocation.allocation", exam_id=exam_id))


@bp.route("/allocation/<int:exam_id>/clear", methods=["POST"])
@admin_required
def clear(exam_id):
    if not request.form.get("confirm_clear"):
        flash("Tick the confirmation box to clear allocations.", "warning")
        return redirect(url_for("allocation.allocation", exam_id=exam_id))
    ok, msg = clear_allocations(exam_id, session["admin_id"])
    flash(msg, "success" if ok else "danger")
    return redirect(url_for("allocation.allocation", exam_id=exam_id))


@bp.route("/allocation/history")
@admin_required
def history():
    exam_id = int_arg("exam_id")
    sql = """
        SELECT r.*, e.exam_name, e.exam_date, su.subject_code, a.username
        FROM allocation_runs r
        JOIN examinations e ON e.exam_id = r.exam_id
        JOIN subjects su ON su.subject_id = e.subject_id
        LEFT JOIN admin_users a ON a.admin_id = r.admin_id
    """
    params = ()
    if exam_id:
        sql += " WHERE r.exam_id = %s"
        params = (exam_id,)
    runs = query_all(sql + " ORDER BY r.run_id DESC LIMIT 200", params)
    return render_template("allocation_history.html", runs=runs, exams=exam_options(),
                           exam_id=exam_id)


# ============================ Student-wise report ============================
def _report_rows(exam_id, dept_id, q):
    where, params = [], []
    if exam_id:
        where.append("v.exam_id = %s")
        params.append(exam_id)
    if dept_id:
        where.append("v.dept_code = (SELECT dept_code FROM departments WHERE dept_id = %s)")
        params.append(dept_id)
    if q:
        where.append("(v.usn LIKE %s OR v.full_name LIKE %s)")
        params += [f"%{q}%", f"%{q}%"]
    sql = "SELECT v.* FROM v_allocation_details v"
    if where:
        sql += " WHERE " + " AND ".join(where)
    return query_all(sql + " ORDER BY v.exam_date, v.start_time, v.usn", tuple(params))


@bp.route("/reports/allocations")
@admin_required
def report():
    exam_id = int_arg("exam_id")
    dept_id = int_arg("dept_id")
    q = (request.args.get("q") or "").strip()
    rows = _report_rows(exam_id, dept_id, q)
    unallocated = []
    if exam_id:
        unallocated = query_all("""
            SELECT st.usn, st.full_name, d.dept_code
            FROM exam_enrollments ee
            JOIN students st ON st.student_id = ee.student_id
            JOIN departments d ON d.dept_id = st.dept_id
            LEFT JOIN seat_allocations sa ON sa.exam_id = ee.exam_id
                                         AND sa.student_id = ee.student_id
            WHERE ee.exam_id = %s AND sa.allocation_id IS NULL
            ORDER BY st.usn
        """, (exam_id,))
    return render_template("allocation_report.html", rows=rows, unallocated=unallocated,
                           exams=exam_options(), departments=departments(),
                           filters={"exam_id": exam_id, "dept_id": dept_id, "q": q})


@bp.route("/reports/allocations.csv")
@admin_required
def report_csv():
    rows = _report_rows(int_arg("exam_id"), int_arg("dept_id"),
                        (request.args.get("q") or "").strip())
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["USN", "Name", "Department", "Subject Code", "Subject", "Exam Date", "Start",
                "End", "Hall", "Room", "Row", "Column", "Seat"])
    for r in rows:
        w.writerow([r["usn"], r["full_name"], r["dept_code"], r["subject_code"], r["subject_name"],
                    r["exam_date"].isoformat(), time_to_str(r["start_time"]),
                    time_to_str(r["end_time"]), r["hall_code"], r["room_number"], r["row_no"],
                    r["col_no"], r["seat_label"]])
    return Response("﻿" + buf.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition":
                             f"attachment; filename=seat_allocations_{date.today()}.csv"})


# ============================ Hall-wise seating plan ============================
def build_seating_blocks(exam, hall_ids):
    """One block per hall: grid of seats with this exam's / other exams' occupants."""
    blocks = []
    for hall_id in hall_ids:
        hall = query_one("SELECT * FROM exam_halls WHERE hall_id = %s", (hall_id,))
        if not hall:
            continue
        seats = query_all("""
            SELECT s.seat_id, s.row_no, s.col_no, s.seat_no, s.seat_label, s.is_active,
                   mine.usn, mine.full_name,
                   (SELECT su2.subject_code FROM seat_allocations sa2
                      JOIN examinations e2 ON e2.exam_id = sa2.exam_id
                      JOIN subjects su2 ON su2.subject_id = e2.subject_id
                     WHERE sa2.seat_id = s.seat_id AND """ + OVERLAP_E2 + """
                     LIMIT 1) AS other_exam
            FROM seats s
            LEFT JOIN (SELECT sa.seat_id, st.usn, st.full_name
                         FROM seat_allocations sa JOIN students st ON st.student_id = sa.student_id
                        WHERE sa.exam_id = %s) mine ON mine.seat_id = s.seat_id
            WHERE s.hall_id = %s
            ORDER BY s.row_no, s.col_no
        """, overlap_params(exam) + (exam["exam_id"], hall_id))
        grid = [[None] * hall["num_cols"] for _ in range(hall["num_rows"])]
        for s in seats:
            grid[s["row_no"] - 1][s["col_no"] - 1] = s
        blocks.append({
            "hall": hall, "grid": grid,
            "allocated": sum(1 for s in seats if s["usn"]),
            "other": sum(1 for s in seats if s["other_exam"]),
            "active": sum(1 for s in seats if s["is_active"]),
        })
    return blocks


@bp.route("/reports/seating")
@admin_required
def seating():
    exam_id = int_arg("exam_id")
    hall_id = int_arg("hall_id")
    exam = query_one("""
        SELECT e.*, su.subject_code, su.subject_name
        FROM examinations e JOIN subjects su ON su.subject_id = e.subject_id
        WHERE e.exam_id = %s
    """, (exam_id,)) if exam_id else None
    halls_used, blocks = [], []
    if exam_id and not exam:
        abort(404)
    if exam:
        halls_used = query_all("""
            SELECT h.hall_id, h.hall_code, h.hall_name, COUNT(*) AS allocated
            FROM seat_allocations sa
            JOIN seats s ON s.seat_id = sa.seat_id
            JOIN exam_halls h ON h.hall_id = s.hall_id
            WHERE sa.exam_id = %s
            GROUP BY h.hall_id, h.hall_code, h.hall_name ORDER BY h.hall_code
        """, (exam_id,))
        ids = [hall_id] if hall_id else [h["hall_id"] for h in halls_used]
        blocks = build_seating_blocks(exam, ids)
    return render_template("hall_seating.html", exams=exam_options(), exam=exam,
                           halls_used=halls_used, blocks=blocks, hall_id=hall_id)


# ============================ Admin USN lookup ============================
@bp.route("/lookup")
@admin_required
def lookup():
    usn = normalize_usn(request.args.get("usn"))
    student, allocations, timetable = None, [], []
    if usn:
        student = query_one("""
            SELECT st.student_id, st.usn, st.full_name, st.semester, d.dept_code, d.dept_name
            FROM students st JOIN departments d ON d.dept_id = st.dept_id WHERE st.usn = %s
        """, (usn,))
        if student:
            timetable = student_timetable(student["student_id"])
            allocations = [t for t in timetable if t["seat_label"]]
        else:
            flash(f"No student found with USN {usn}.", "warning")
    return render_template("student_lookup.html", student=student, allocations=allocations,
                           timetable=timetable, usn=usn, admin_view=True)


def student_timetable(student_id):
    """All enrolled exams of a student with allocation details (LEFT JOIN)."""
    return query_all("""
        SELECT e.exam_id, e.exam_name, e.exam_type, e.exam_date, e.start_time, e.end_time,
               su.subject_code, su.subject_name,
               v.hall_code, v.hall_name, v.building, v.room_number,
               v.row_no, v.col_no, v.seat_no, v.seat_label
        FROM exam_enrollments ee
        JOIN examinations e ON e.exam_id = ee.exam_id
        JOIN subjects su ON su.subject_id = e.subject_id
        LEFT JOIN v_allocation_details v ON v.exam_id = ee.exam_id
                                         AND v.student_id = ee.student_id
        WHERE ee.student_id = %s
        ORDER BY e.exam_date, e.start_time
    """, (student_id,))
