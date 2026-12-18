"""Student management (CRUD + profile view)."""
import mysql.connector
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

from auth import admin_required
from db import execute, friendly_error, query_all, query_one
from validators import clean_student

from .common import departments, flash_errors

bp = Blueprint("students", __name__, url_prefix="/admin/students")


@bp.route("/")
@admin_required
def list_():
    dept_id = request.args.get("dept_id", type=int)
    semester = request.args.get("semester", type=int)
    q = (request.args.get("q") or "").strip()

    where, params = [], []
    if dept_id:
        where.append("st.dept_id = %s")
        params.append(dept_id)
    if semester:
        where.append("st.semester = %s")
        params.append(semester)
    if q:
        where.append("(st.usn LIKE %s OR st.full_name LIKE %s)")
        like = f"%{q}%"
        params += [like, like]
    sql = """
        SELECT st.student_id, st.usn, st.full_name, st.semester, st.section, st.email, st.phone,
               d.dept_code,
               (SELECT COUNT(*) FROM exam_enrollments ee WHERE ee.student_id = st.student_id) AS exams
        FROM students st JOIN departments d ON d.dept_id = st.dept_id
    """
    if where:
        sql += " WHERE " + " AND ".join(where)
    rows = query_all(sql + " ORDER BY st.usn", tuple(params))
    return render_template("students.html", students=rows, departments=departments(),
                           filters={"dept_id": dept_id, "semester": semester, "q": q})


@bp.route("/<int:student_id>")
@admin_required
def view(student_id):
    student = query_one("""
        SELECT st.*, d.dept_code, d.dept_name
        FROM students st JOIN departments d ON d.dept_id = st.dept_id
        WHERE st.student_id = %s
    """, (student_id,))
    if not student:
        abort(404)
    exams = query_all("""
        SELECT e.exam_id, e.exam_name, e.exam_date, e.start_time, e.end_time,
               su.subject_code, v.hall_code, v.room_number, v.seat_label, v.row_no, v.col_no
        FROM exam_enrollments ee
        JOIN examinations e ON e.exam_id = ee.exam_id
        JOIN subjects su ON su.subject_id = e.subject_id
        LEFT JOIN v_allocation_details v ON v.exam_id = ee.exam_id AND v.student_id = ee.student_id
        WHERE ee.student_id = %s
        ORDER BY e.exam_date, e.start_time
    """, (student_id,))
    return render_template("student_view.html", student=student, exams=exams)


@bp.route("/new", methods=["GET", "POST"])
@bp.route("/<int:student_id>/edit", methods=["GET", "POST"])
@admin_required
def form(student_id=None):
    record = None
    if student_id:
        record = query_one("SELECT * FROM students WHERE student_id = %s", (student_id,))
        if not record:
            abort(404)
    if request.method == "POST":
        data, errors = clean_student(request.form)
        if not errors:
            params = (data["usn"], data["full_name"], data["dept_id"], data["semester"],
                      data["section"], data["date_of_birth"], data["email"], data["phone"])
            try:
                if student_id:
                    execute("UPDATE students SET usn=%s, full_name=%s, dept_id=%s, semester=%s, "
                            "section=%s, date_of_birth=%s, email=%s, phone=%s WHERE student_id=%s",
                            params + (student_id,))
                    flash(f"Student {data['usn']} updated.", "success")
                else:
                    execute("INSERT INTO students (usn, full_name, dept_id, semester, section, "
                            "date_of_birth, email, phone) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
                            params)
                    flash(f"Student {data['usn']} added.", "success")
                return redirect(url_for("students.list_"))
            except mysql.connector.Error as err:
                msg = friendly_error(err)
                if err.errno == 1062:
                    msg = "A student with this USN or e-mail already exists."
                errors.append(msg)
        flash_errors(errors)
        record = {**(record or {}), **data}
    return render_template("student_form.html", record=record, editing=bool(student_id),
                           departments=departments())


@bp.route("/<int:student_id>/delete", methods=["POST"])
@admin_required
def delete(student_id):
    try:
        _, n = execute("DELETE FROM students WHERE student_id = %s", (student_id,))
        flash("Student deleted." if n else "Student not found.", "success" if n else "warning")
    except mysql.connector.Error as err:
        if err.errno in (1451, 1217):
            flash("Cannot delete: the student is enrolled in examinations. "
                  "Remove the enrollments first (referential integrity).", "danger")
        else:
            flash(friendly_error(err), "danger")
    return redirect(url_for("students.list_"))
