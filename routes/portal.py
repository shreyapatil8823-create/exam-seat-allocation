"""Student portal (USN + password login) and the printable seat allotment slip."""
from flask import Blueprint, abort, g, render_template, session

from auth import student_required
from db import query_one

from .allocation import student_timetable

bp = Blueprint("portal", __name__)


@bp.route("/student/")
@student_required
def home():
    timetable = student_timetable(g.user["student_id"])
    allocations = [t for t in timetable if t["seat_label"]]
    return render_template("student_lookup.html", student=g.user, allocations=allocations,
                           timetable=timetable, usn=g.user["usn"], admin_view=False)


@bp.route("/student/timetable")
@student_required
def timetable():
    return render_template("student_timetable.html", student=g.user,
                           timetable=student_timetable(g.user["student_id"]), admin_view=False)


@bp.route("/admin/students/<int:student_id>/timetable")
def admin_timetable(student_id):
    if session.get("role") != "admin":
        abort(403)
    student = query_one("""
        SELECT st.student_id, st.usn, st.full_name, st.semester, d.dept_code, d.dept_name
        FROM students st JOIN departments d ON d.dept_id = st.dept_id WHERE st.student_id = %s
    """, (student_id,))
    if not student:
        abort(404)
    return render_template("student_timetable.html", student=student,
                           timetable=student_timetable(student_id), admin_view=True)


@bp.route("/slip/<int:exam_id>/<int:student_id>")
def seat_slip(exam_id, student_id):
    """Printable slip. Students may only open their own; admins may open any."""
    role = session.get("role")
    if role == "student":
        if session.get("student_id") != student_id:
            abort(403)
    elif role != "admin":
        abort(403)
    slip = query_one("SELECT * FROM v_allocation_details WHERE exam_id = %s AND student_id = %s",
                     (exam_id, student_id))
    if not slip:
        abort(404)
    return render_template("seat_slip.html", slip=slip)
