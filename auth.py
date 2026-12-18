"""Authentication: admin and student password login, sessions and role-based access."""
from datetime import datetime
from functools import wraps

from flask import (Blueprint, abort, flash, g, redirect, render_template,
                   request, session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash

from db import execute, query_one
from validators import USN_RE, normalize_usn, validate_new_password

bp = Blueprint("auth", __name__)

# Dummy hash so failed lookups take as long as real checks (no username probing).
_DUMMY_HASH = generate_password_hash("not-a-real-password", method="pbkdf2:sha256")


def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if session.get("role") != "admin":
            if session.get("role") == "student":
                abort(403)
            flash("Please log in as administrator to continue.", "warning")
            return redirect(url_for("auth.login", next=request.path))
        return view(*args, **kwargs)
    return wrapped


def student_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if session.get("role") != "student":
            if session.get("role") == "admin":
                abort(403)
            flash("Please log in with your USN and password.", "warning")
            return redirect(url_for("auth.login", tab="student"))
        if (getattr(g, "user", None) and g.user.get("must_change_password")
                and request.endpoint != "auth.student_change_password"):
            flash("Change your temporary password before continuing.", "warning")
            return redirect(url_for("auth.student_change_password"))
        return view(*args, **kwargs)
    return wrapped


def load_current_user():
    """Populate g.user for templates; drop stale sessions."""
    g.user = None
    role = session.get("role")
    if role == "admin":
        g.user = query_one(
            "SELECT admin_id, username, full_name, must_change_password "
            "FROM admin_users WHERE admin_id = %s", (session.get("admin_id"),))
    elif role == "student":
        g.user = query_one(
            "SELECT st.student_id, st.usn, st.full_name, st.semester, st.section, "
            "st.must_change_password, d.dept_code, d.dept_name "
            "FROM students st JOIN departments d ON d.dept_id = st.dept_id "
            "WHERE st.student_id = %s", (session.get("student_id"),))
    if role and g.user is None:
        session.clear()


def _safe_next(target):
    return target if target and target.startswith("/") and not target.startswith("//") else None


@bp.route("/login", methods=["GET", "POST"])
def login():
    if session.get("role") == "admin":
        return redirect(url_for("dashboard.index"))
    if session.get("role") == "student":
        return redirect(url_for("portal.home"))

    tab = request.values.get("tab", "admin")
    if request.method == "POST":
        if tab == "student":
            usn = normalize_usn(request.form.get("usn"))
            password = request.form.get("password") or ""
            student = None
            if USN_RE.match(usn) and password:
                student = query_one(
                    "SELECT student_id, full_name, password_hash, must_change_password "
                    "FROM students WHERE usn = %s", (usn,))
            if student and student["password_hash"] and check_password_hash(student["password_hash"], password):
                session.clear()
                session.permanent = True
                session["role"] = "student"
                session["student_id"] = student["student_id"]
                flash(f"Welcome, {student['full_name']}.", "success")
                if student["must_change_password"]:
                    return redirect(url_for("auth.student_change_password"))
                return redirect(url_for("portal.home"))
            check_password_hash(_DUMMY_HASH, password or "not-a-real-password")
            flash("Invalid USN or password.", "danger")
        else:
            username = (request.form.get("username") or "").strip()
            password = request.form.get("password") or ""
            admin = query_one(
                "SELECT admin_id, password_hash, full_name, must_change_password "
                "FROM admin_users WHERE username = %s", (username,))
            if admin and check_password_hash(admin["password_hash"], password):
                session.clear()
                session.permanent = True
                session["role"] = "admin"
                session["admin_id"] = admin["admin_id"]
                execute("UPDATE admin_users SET last_login = %s WHERE admin_id = %s",
                        (datetime.now(), admin["admin_id"]))
                flash(f"Signed in as {admin['full_name']}.", "success")
                return redirect(_safe_next(request.args.get("next")) or url_for("dashboard.index"))
            if not admin:
                check_password_hash(_DUMMY_HASH, password)
            flash("Invalid username or password.", "danger")
    return render_template("login.html", tab=tab)


@bp.route("/student/change-password", methods=["GET", "POST"])
@student_required
def student_change_password():
    if request.method == "POST":
        current = request.form.get("current_password") or ""
        new = request.form.get("new_password") or ""
        confirm = request.form.get("confirm_password") or ""
        row = query_one("SELECT password_hash FROM students WHERE student_id = %s",
                        (session["student_id"],))
        errors = []
        if not row or not row["password_hash"] or not check_password_hash(row["password_hash"], current):
            errors.append("Current password is incorrect.")
        errors += validate_new_password(new, confirm)
        if new and new == current:
            errors.append("New password must differ from the current one.")
        if errors:
            for error in errors:
                flash(error, "danger")
        else:
            execute("UPDATE students SET password_hash = %s, must_change_password = FALSE "
                    "WHERE student_id = %s",
                    (generate_password_hash(new, method="pbkdf2:sha256"), session["student_id"]))
            flash("Password changed successfully.", "success")
            return redirect(url_for("portal.home"))
    return render_template("student_change_password.html")


@bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("auth.login"))


@bp.route("/admin/change-password", methods=["GET", "POST"])
@admin_required
def change_password():
    if request.method == "POST":
        current = request.form.get("current_password") or ""
        new = request.form.get("new_password") or ""
        confirm = request.form.get("confirm_password") or ""
        row = query_one("SELECT password_hash FROM admin_users WHERE admin_id = %s",
                        (session["admin_id"],))
        errors = []
        if not row or not check_password_hash(row["password_hash"], current):
            errors.append("Current password is incorrect.")
        errors += validate_new_password(new, confirm)
        if new and new == current:
            errors.append("New password must differ from the current one.")
        if errors:
            for e in errors:
                flash(e, "danger")
        else:
            execute("UPDATE admin_users SET password_hash = %s, must_change_password = FALSE "
                    "WHERE admin_id = %s",
                    (generate_password_hash(new, method="pbkdf2:sha256"), session["admin_id"]))
            flash("Password changed successfully.", "success")
            return redirect(url_for("dashboard.index"))
    return render_template("change_password.html")
