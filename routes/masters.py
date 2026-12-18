"""Master data: departments, subjects, examination halls and physical seats."""
import mysql.connector
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for

from auth import admin_required
from db import execute, friendly_error, query_all, query_one, scalar, transaction
from validators import clean_department, clean_hall, clean_subject

from .common import departments, flash_errors

bp = Blueprint("masters", __name__, url_prefix="/admin")


# ============================ Departments ============================
@bp.route("/departments")
@admin_required
def departments_list():
    rows = query_all("""
        SELECT d.dept_id, d.dept_code, d.dept_name, d.hod_name,
               (SELECT COUNT(*) FROM students st WHERE st.dept_id = d.dept_id) AS student_count,
               (SELECT COUNT(*) FROM subjects su WHERE su.dept_id = d.dept_id) AS subject_count
        FROM departments d ORDER BY d.dept_code
    """)
    return render_template("departments.html", departments=rows)


@bp.route("/departments/new", methods=["GET", "POST"])
@bp.route("/departments/<int:dept_id>/edit", methods=["GET", "POST"])
@admin_required
def department_form(dept_id=None):
    record = None
    if dept_id:
        record = query_one("SELECT * FROM departments WHERE dept_id = %s", (dept_id,))
        if not record:
            abort(404)
    if request.method == "POST":
        data, errors = clean_department(request.form)
        if not errors:
            try:
                if dept_id:
                    execute("UPDATE departments SET dept_code=%s, dept_name=%s, hod_name=%s "
                            "WHERE dept_id=%s",
                            (data["dept_code"], data["dept_name"], data["hod_name"], dept_id))
                    flash("Department updated.", "success")
                else:
                    execute("INSERT INTO departments (dept_code, dept_name, hod_name) "
                            "VALUES (%s, %s, %s)",
                            (data["dept_code"], data["dept_name"], data["hod_name"]))
                    flash("Department added.", "success")
                return redirect(url_for("masters.departments_list"))
            except mysql.connector.Error as err:
                errors.append(friendly_error(err))
        flash_errors(errors)
        record = {**(record or {}), **data}
    return render_template("department_form.html", record=record, editing=bool(dept_id))


@bp.route("/departments/<int:dept_id>/delete", methods=["POST"])
@admin_required
def department_delete(dept_id):
    try:
        _, n = execute("DELETE FROM departments WHERE dept_id = %s", (dept_id,))
        flash("Department deleted." if n else "Department not found.", "success" if n else "warning")
    except mysql.connector.Error as err:
        flash(friendly_error(err) + " Move or delete its students and subjects first.", "danger")
    return redirect(url_for("masters.departments_list"))


# ============================ Subjects ============================
@bp.route("/subjects")
@admin_required
def subjects_list():
    dept_id = request.args.get("dept_id", type=int)
    sql = """
        SELECT su.subject_id, su.subject_code, su.subject_name, su.semester, su.credits,
               d.dept_code,
               (SELECT COUNT(*) FROM examinations e WHERE e.subject_id = su.subject_id) AS exam_count
        FROM subjects su JOIN departments d ON d.dept_id = su.dept_id
    """
    params = ()
    if dept_id:
        sql += " WHERE su.dept_id = %s"
        params = (dept_id,)
    rows = query_all(sql + " ORDER BY su.semester, su.subject_code", params)
    return render_template("subjects.html", subjects=rows, departments=departments(),
                           dept_id=dept_id)


@bp.route("/subjects/new", methods=["GET", "POST"])
@bp.route("/subjects/<int:subject_id>/edit", methods=["GET", "POST"])
@admin_required
def subject_form(subject_id=None):
    record = None
    if subject_id:
        record = query_one("SELECT * FROM subjects WHERE subject_id = %s", (subject_id,))
        if not record:
            abort(404)
    if request.method == "POST":
        data, errors = clean_subject(request.form)
        if not errors:
            params = (data["subject_code"], data["subject_name"], data["dept_id"],
                      data["semester"], data["credits"])
            try:
                if subject_id:
                    execute("UPDATE subjects SET subject_code=%s, subject_name=%s, dept_id=%s, "
                            "semester=%s, credits=%s WHERE subject_id=%s", params + (subject_id,))
                    flash("Subject updated.", "success")
                else:
                    execute("INSERT INTO subjects (subject_code, subject_name, dept_id, semester, "
                            "credits) VALUES (%s, %s, %s, %s, %s)", params)
                    flash("Subject added.", "success")
                return redirect(url_for("masters.subjects_list"))
            except mysql.connector.Error as err:
                errors.append(friendly_error(err))
        flash_errors(errors)
        record = {**(record or {}), **data}
    return render_template("subject_form.html", record=record, editing=bool(subject_id),
                           departments=departments())


@bp.route("/subjects/<int:subject_id>/delete", methods=["POST"])
@admin_required
def subject_delete(subject_id):
    try:
        _, n = execute("DELETE FROM subjects WHERE subject_id = %s", (subject_id,))
        flash("Subject deleted." if n else "Subject not found.", "success" if n else "warning")
    except mysql.connector.Error as err:
        flash(friendly_error(err) + " Delete its examinations first.", "danger")
    return redirect(url_for("masters.subjects_list"))


# ============================ Halls ============================
@bp.route("/halls")
@admin_required
def halls_list():
    rows = query_all("""
        SELECT v.*,
               (SELECT COUNT(*) FROM seat_allocations sa JOIN seats s ON s.seat_id = sa.seat_id
                 WHERE s.hall_id = v.hall_id) AS allocation_count
        FROM v_hall_inventory v ORDER BY v.hall_code
    """)
    totals = {
        "capacity": sum(r["capacity"] for r in rows),
        "active": sum(int(r["active_seats"]) for r in rows if r["is_active"]),
    }
    return render_template("halls.html", halls=rows, totals=totals)


def _hall_has_allocations(hall_id):
    return scalar("SELECT COUNT(*) FROM seat_allocations sa JOIN seats s ON s.seat_id = sa.seat_id "
                  "WHERE s.hall_id = %s", (hall_id,)) > 0


@bp.route("/halls/new", methods=["GET", "POST"])
@bp.route("/halls/<int:hall_id>/edit", methods=["GET", "POST"])
@admin_required
def hall_form(hall_id=None):
    record = None
    if hall_id:
        record = query_one("SELECT * FROM exam_halls WHERE hall_id = %s", (hall_id,))
        if not record:
            abort(404)
    if request.method == "POST":
        data, errors = clean_hall(request.form)
        if not errors and hall_id:
            resized = (data["num_rows"], data["num_cols"]) != (record["num_rows"], record["num_cols"])
            if (resized or (record["is_active"] and not data["is_active"])) \
                    and _hall_has_allocations(hall_id):
                errors.append("This hall has seat allocations. Clear them before resizing "
                              "or deactivating the hall.")
        if not errors:
            params = (data["hall_code"], data["hall_name"], data["building"], data["room_number"],
                      data["floor_no"], data["num_rows"], data["num_cols"], data["is_active"])
            try:
                with transaction() as cur:
                    if hall_id:
                        cur.execute("UPDATE exam_halls SET hall_code=%s, hall_name=%s, building=%s, "
                                    "room_number=%s, floor_no=%s, num_rows=%s, num_cols=%s, "
                                    "is_active=%s WHERE hall_id=%s", params + (hall_id,))
                        if resized:  # regenerate the physical grid
                            cur.execute("DELETE FROM seats WHERE hall_id = %s", (hall_id,))
                            cur.execute("CALL sp_generate_seats(%s)", (hall_id,))
                        msg = "Hall updated" + (" and seats regenerated." if resized else ".")
                    else:
                        cur.execute("INSERT INTO exam_halls (hall_code, hall_name, building, "
                                    "room_number, floor_no, num_rows, num_cols, is_active) "
                                    "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)", params)
                        new_id = cur.lastrowid
                        cur.execute("CALL sp_generate_seats(%s)", (new_id,))
                        msg = f"Hall added with {data['num_rows'] * data['num_cols']} seats."
                flash(msg, "success")
                return redirect(url_for("masters.halls_list"))
            except mysql.connector.Error as err:
                errors.append(friendly_error(err))
        flash_errors(errors)
        record = {**(record or {}), **data}
    return render_template("hall_form.html", record=record, editing=bool(hall_id))


@bp.route("/halls/<int:hall_id>/delete", methods=["POST"])
@admin_required
def hall_delete(hall_id):
    try:
        _, n = execute("DELETE FROM exam_halls WHERE hall_id = %s", (hall_id,))
        flash("Hall and its seats deleted." if n else "Hall not found.",
              "success" if n else "warning")
    except mysql.connector.Error as err:
        flash(friendly_error(err) + " Clear the hall's seat allocations first.", "danger")
    return redirect(url_for("masters.halls_list"))


@bp.route("/halls/<int:hall_id>/seats")
@admin_required
def hall_seats(hall_id):
    hall = query_one("SELECT * FROM v_hall_inventory WHERE hall_id = %s", (hall_id,))
    if not hall:
        abort(404)
    seats = query_all("""
        SELECT s.seat_id, s.row_no, s.col_no, s.seat_no, s.seat_label, s.is_active,
               COUNT(sa.allocation_id) AS allocation_count
        FROM seats s LEFT JOIN seat_allocations sa ON sa.seat_id = s.seat_id
        WHERE s.hall_id = %s
        GROUP BY s.seat_id, s.row_no, s.col_no, s.seat_no, s.seat_label, s.is_active
        ORDER BY s.row_no, s.col_no
    """, (hall_id,))
    grid = [[None] * hall["num_cols"] for _ in range(hall["num_rows"])]
    for s in seats:
        grid[s["row_no"] - 1][s["col_no"] - 1] = s
    return render_template("hall_seats.html", hall=hall, grid=grid)


@bp.route("/halls/<int:hall_id>/seats/<int:seat_id>/toggle", methods=["POST"])
@admin_required
def seat_toggle(hall_id, seat_id):
    try:
        _, n = execute("UPDATE seats SET is_active = NOT is_active "
                       "WHERE seat_id = %s AND hall_id = %s", (seat_id, hall_id))
        if n:
            flash("Seat status updated.", "success")
        else:
            flash("Seat not found.", "warning")
    except mysql.connector.Error as err:
        flash(friendly_error(err), "danger")
    return redirect(url_for("masters.hall_seats", hall_id=hall_id))
