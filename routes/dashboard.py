"""Admin dashboard: summary cards, charts data, upcoming exams, recent runs."""
from flask import Blueprint, render_template

from auth import admin_required
from db import query_all, query_one

bp = Blueprint("dashboard", __name__, url_prefix="/admin")


@bp.route("/")
@admin_required
def index():
    stats = query_one("""
        SELECT
          (SELECT COUNT(*) FROM students)                                   AS students,
          (SELECT COUNT(*) FROM examinations)                               AS exams,
          (SELECT COUNT(*) FROM exam_halls WHERE is_active = TRUE)          AS halls,
          (SELECT COUNT(*) FROM seat_allocations)                           AS allocations,
          (SELECT COUNT(*) FROM seats s JOIN exam_halls h ON h.hall_id = s.hall_id
            WHERE s.is_active = TRUE AND h.is_active = TRUE)                AS active_seats,
          (SELECT COUNT(*) FROM examinations WHERE exam_date >= CURDATE())  AS upcoming
    """)
    upcoming = query_all("""
        SELECT * FROM v_exam_allocation_status
        WHERE exam_date >= CURDATE()
        ORDER BY exam_date, start_time LIMIT 6
    """)
    exam_chart = query_all("""
        SELECT subject_code, enrolled, allocated FROM v_exam_allocation_status
        ORDER BY exam_date, start_time
    """)
    dept_chart = query_all("""
        SELECT d.dept_code, COUNT(sa.allocation_id) AS allocated
        FROM departments d
        LEFT JOIN students st ON st.dept_id = d.dept_id
        LEFT JOIN seat_allocations sa ON sa.student_id = st.student_id
        GROUP BY d.dept_id, d.dept_code
        HAVING COUNT(st.student_id) > 0
        ORDER BY d.dept_code
    """)
    recent_runs = query_all("""
        SELECT r.run_at, r.action, r.status, r.allocated_count, r.enrolled_count,
               s.subject_code
        FROM allocation_runs r
        JOIN examinations e ON e.exam_id = r.exam_id
        JOIN subjects s ON s.subject_id = e.subject_id
        ORDER BY r.run_id DESC LIMIT 5
    """)
    return render_template("dashboard.html", stats=stats, upcoming=upcoming,
                           exam_chart=exam_chart, dept_chart=dept_chart,
                           recent_runs=recent_runs)
