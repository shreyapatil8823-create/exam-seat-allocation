"""Examination scheduling and student enrollment management."""
import mysql.connector
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

from auth import admin_required
from db import execute, friendly_error, query_all, query_one, scalar
from validators import USN_RE, clean_exam, normalize_usn

from .common import OVERLAP_E2, departments, exam_options, flash_errors, int_arg, overlap_params

bp = Blueprint("exams", __name__, url_prefix="/admin")


def _subjects():
    return query_all("SELECT su.subject_id, su.subject_code, su.subject_name, su.semester, "
                     "d.dept_code FROM subjects su JOIN departments d ON d.dept_id = su.dept_id "
                     "ORDER BY su.subject_code")


# ============================ Examinations ============================
@bp.route("/examinations")
@admin_required
def exams_list():
    show = request.args.get("show", "all")
    sql = "SELECT * FROM v_exam_allocation_status"
    if show == "upcoming":
        sql += " WHERE exam_date >= CURDATE()"
    elif show == "past":
        sql += " WHERE exam_date < CURDATE()"
    rows = query_all(sql + " ORDER BY exam_date, start_time, subject_code")
    return render_template("examinations.html", exams=rows, show=show)


@bp.route("/examinations/new", methods=["GET", "POST"])
@bp.route("/examinations/<int:exam_id>/edit", methods=["GET", "POST"])
@admin_required
def exam_form(exam_id=None):
    record = None
    if exam_id:
        record = query_one("SELECT * FROM examinations WHERE exam_id = %s", (exam_id,))
        if not record:
            abort(404)
    if request.method == "POST":
        data, errors = clean_exam(request.form)
        if not errors:
            params = (data["subject_id"], data["exam_name"], data["exam_type"],
                      data["academic_year"], data["exam_date"], data["start_time"],
                      data["end_time"])
            try:
                if exam_id:
                    # trg_exam_reschedule blocks clashes and allocated-exam reschedules
                    execute("UPDATE examinations SET subject_id=%s, exam_name=%s, exam_type=%s, "
                            "academic_year=%s, exam_date=%s, start_time=%s, end_time=%s "
                            "WHERE exam_id=%s", params + (exam_id,))
                    flash("Examination updated.", "success")
                else:
                    execute("INSERT INTO examinations (subject_id, exam_name, exam_type, "
                            "academic_year, exam_date, start_time, end_time) "
                            "VALUES (%s, %s, %s, %s, %s, %s, %s)", params)
                    flash("Examination scheduled. Next: enroll students.", "success")
                return redirect(url_for("exams.exams_list"))
            except mysql.connector.Error as err:
                msg = friendly_error(err)
                if err.errno == 1062:
                    msg = "This subject already has an examination at that date and start time."
                errors.append(msg)
        flash_errors(errors)
        record = {**(record or {}), **data}
    return render_template("exam_form.html", record=record, editing=bool(exam_id),
                           subjects=_subjects())


@bp.route("/examinations/<int:exam_id>/delete", methods=["POST"])
@admin_required
def exam_delete(exam_id):
    if scalar("SELECT COUNT(*) FROM seat_allocations WHERE exam_id = %s", (exam_id,)):
        flash("This examination has seat allocations. Clear them on the Allocation page "
              "before deleting.", "danger")
        return redirect(url_for("exams.exams_list"))
    try:
        _, n = execute("DELETE FROM examinations WHERE exam_id = %s", (exam_id,))
        flash("Examination and its enrollments deleted." if n else "Examination not found.",
              "success" if n else "warning")
    except mysql.connector.Error as err:
        flash(friendly_error(err), "danger")
    return redirect(url_for("exams.exams_list"))


# ============================ Enrollments ============================
def _exam(exam_id):
    return query_one("""
        SELECT e.*, su.subject_code, su.subject_name, su.dept_id AS subject_dept_id,
               su.semester AS subject_semester
        FROM examinations e JOIN subjects su ON su.subject_id = e.subject_id
        WHERE e.exam_id = %s
    """, (exam_id,))


@bp.route("/enrollments")
@admin_required
def enrollments():
    exam_id = int_arg("exam_id")
    exam = _exam(exam_id) if exam_id else None
    enrolled = []
    if exam:
        enrolled = query_all("""
            SELECT st.student_id, st.usn, st.full_name, st.semester, d.dept_code,
                   ee.enrolled_at, v.hall_code, v.seat_label
            FROM exam_enrollments ee
            JOIN students st ON st.student_id = ee.student_id
            JOIN departments d ON d.dept_id = st.dept_id
            LEFT JOIN v_allocation_details v ON v.exam_id = ee.exam_id
                                             AND v.student_id = ee.student_id
            WHERE ee.exam_id = %s ORDER BY st.usn
        """, (exam_id,))
    return render_template("enrollments.html", exams=exam_options(), exam=exam,
                           enrolled=enrolled, departments=departments())


@bp.route("/enrollments/<int:exam_id>/bulk", methods=["POST"])
@admin_required
def enroll_bulk(exam_id):
    exam = _exam(exam_id)
    if not exam:
        abort(404)
    dept_id = int_arg("dept_id", request.form)
    semester = int_arg("semester", request.form)
    if not dept_id or not semester or semester > 8:
        flash("Choose a department and a semester (1-8).", "danger")
        return redirect(url_for("exams.enrollments", exam_id=exam_id))

    ov = overlap_params(exam)
    base = ("FROM students st WHERE st.dept_id = %s AND st.semester = %s "
            "AND NOT EXISTS (SELECT 1 FROM exam_enrollments x "
            "                WHERE x.exam_id = %s AND x.student_id = st.student_id) ")
    clash = ("EXISTS (SELECT 1 FROM exam_enrollments o JOIN examinations e2 ON e2.exam_id = o.exam_id "
             "        WHERE o.student_id = st.student_id AND " + OVERLAP_E2 + ")")
    p = (dept_id, semester, exam_id)
    clashing = query_all("SELECT st.usn " + base + "AND " + clash + " ORDER BY st.usn", p + ov)
    try:
        _, added = execute("INSERT INTO exam_enrollments (exam_id, student_id) "
                           "SELECT %s, st.student_id " + base + "AND NOT " + clash,
                           (exam_id,) + p + ov)
    except mysql.connector.Error as err:
        flash(friendly_error(err), "danger")
        return redirect(url_for("exams.enrollments", exam_id=exam_id))
    flash(f"Enrolled {added} student(s).", "success" if added else "info")
    if clashing:
        flash(f"Skipped {len(clashing)} student(s) with an overlapping exam: "
              + ", ".join(r["usn"] for r in clashing[:10])
              + (" ..." if len(clashing) > 10 else ""), "warning")
    if added and scalar("SELECT COUNT(*) FROM seat_allocations WHERE exam_id=%s", (exam_id,)):
        flash("This exam is already allocated - run allocation again (reallocate) "
              "to seat the newly enrolled students.", "info")
    return redirect(url_for("exams.enrollments", exam_id=exam_id))


@bp.route("/enrollments/<int:exam_id>/add", methods=["POST"])
@admin_required
def enroll_one(exam_id):
    if not _exam(exam_id):
        abort(404)
    usn = normalize_usn(request.form.get("usn"))
    if not USN_RE.match(usn):
        flash("Enter a valid USN (e.g. 1XX23CS001).", "danger")
        return redirect(url_for("exams.enrollments", exam_id=exam_id))
    student = query_one("SELECT student_id FROM students WHERE usn = %s", (usn,))
    if not student:
        flash(f"No student with USN {usn}.", "danger")
        return redirect(url_for("exams.enrollments", exam_id=exam_id))
    try:
        execute("INSERT INTO exam_enrollments (exam_id, student_id) VALUES (%s, %s)",
                (exam_id, student["student_id"]))
        flash(f"{usn} enrolled.", "success")
    except mysql.connector.Error as err:
        flash(f"{usn} is already enrolled in this examination." if err.errno == 1062
              else friendly_error(err), "danger")
    return redirect(url_for("exams.enrollments", exam_id=exam_id))


@bp.route("/enrollments/<int:exam_id>/remove/<int:student_id>", methods=["POST"])
@admin_required
def enroll_remove(exam_id, student_id):
    try:
        _, n = execute("DELETE FROM exam_enrollments WHERE exam_id = %s AND student_id = %s",
                       (exam_id, student_id))
        flash("Enrollment removed (any seat for this exam was released)." if n
              else "Enrollment not found.", "success" if n else "warning")
    except mysql.connector.Error as err:
        flash(friendly_error(err), "danger")
    return redirect(url_for("exams.enrollments", exam_id=exam_id))
