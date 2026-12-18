"""Small helpers shared by route modules."""
from flask import flash, request

from db import query_all

OVERLAP_E2 = ("e2.exam_date = %s AND e2.start_time < %s AND e2.end_time > %s "
              "AND e2.exam_id <> %s")


def flash_errors(errors):
    for e in errors:
        flash(e, "danger")


def int_arg(name, source=None):
    """Positive int from query string / form, else None."""
    raw = (source if source is not None else request.values).get(name, "")
    try:
        value = int(raw)
        return value if value > 0 else None
    except (TypeError, ValueError):
        return None


def departments():
    return query_all("SELECT dept_id, dept_code, dept_name FROM departments ORDER BY dept_code")


def exam_options():
    return query_all(
        "SELECT e.exam_id, e.exam_name, e.exam_date, e.start_time, e.end_time, s.subject_code "
        "FROM examinations e JOIN subjects s ON s.subject_id = e.subject_id "
        "ORDER BY e.exam_date, e.start_time, s.subject_code")


def overlap_params(exam):
    return (exam["exam_date"], exam["end_time"], exam["start_time"], exam["exam_id"])
