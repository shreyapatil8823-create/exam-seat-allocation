"""Server-side form validation helpers.

Each `clean_*` function returns (data_dict, errors_list). Routes re-render the
form with the submitted values when errors is non-empty.
"""
import re
from datetime import date, datetime, time, timedelta

USN_RE = re.compile(r"^[1-4][A-Z]{2}[0-9]{2}[A-Z]{2,3}[0-9]{3}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_RE = re.compile(r"^[0-9+ -]{7,15}$")
CODE_RE = re.compile(r"^[A-Z0-9]{2,12}$")
DEPT_CODE_RE = re.compile(r"^[A-Z]{2,10}$")
ACAD_YEAR_RE = re.compile(r"^(\d{4})-(\d{2})$")
EXAM_TYPES = ("CIE", "SEE", "MAKEUP")


def _s(form, key):
    return (form.get(key) or "").strip()


def _int(value, field, errors, lo=None, hi=None):
    try:
        n = int(value)
    except (TypeError, ValueError):
        errors.append(f"{field} must be a whole number.")
        return None
    if (lo is not None and n < lo) or (hi is not None and n > hi):
        errors.append(f"{field} must be between {lo} and {hi}.")
        return None
    return n


def _date(value, field, errors):
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except (TypeError, ValueError):
        errors.append(f"{field} must be a valid date (YYYY-MM-DD).")
        return None


def _time(value, field, errors):
    for fmt in ("%H:%M", "%H:%M:%S"):
        try:
            return datetime.strptime(value, fmt).time()
        except (TypeError, ValueError):
            continue
    errors.append(f"{field} must be a valid time (HH:MM).")
    return None


def normalize_usn(value):
    return re.sub(r"\s+", "", (value or "")).upper()


def clean_department(form):
    errors = []
    data = {
        "dept_code": _s(form, "dept_code").upper(),
        "dept_name": _s(form, "dept_name"),
        "hod_name": _s(form, "hod_name") or None,
    }
    if not DEPT_CODE_RE.match(data["dept_code"]):
        errors.append("Department code must be 2-10 capital letters (e.g. CSE).")
    if not (3 <= len(data["dept_name"]) <= 100):
        errors.append("Department name must be 3-100 characters.")
    if data["hod_name"] and len(data["hod_name"]) > 100:
        errors.append("HOD name is too long.")
    return data, errors


def clean_student(form):
    errors = []
    data = {
        "usn": normalize_usn(form.get("usn")),
        "full_name": _s(form, "full_name"),
        "dept_id": _int(_s(form, "dept_id"), "Department", errors, 1),
        "semester": _int(_s(form, "semester"), "Semester", errors, 1, 8),
        "section": _s(form, "section").upper() or None,
        "date_of_birth": (_date(_s(form, "date_of_birth"), "Date of birth", errors)
                          if _s(form, "date_of_birth") else None),
        "email": _s(form, "email").lower() or None,
        "phone": _s(form, "phone") or None,
    }
    if not USN_RE.match(data["usn"]):
        errors.append("USN format is invalid. Expected e.g. 1XX23CS001.")
    if not (2 <= len(data["full_name"]) <= 100) or not re.match(r"^[A-Za-z .'-]+$", data["full_name"]):
        errors.append("Full name must be 2-100 letters (spaces, . ' - allowed).")
    if data["section"] and data["section"] not in ("A", "B", "C", "D"):
        errors.append("Section must be A, B, C or D.")
    dob = data["date_of_birth"]
    if dob and not (date(1950, 1, 1) <= dob <= date.today() - timedelta(days=365 * 15)):
        errors.append("Date of birth is not plausible for an engineering student.")
    if data["email"] and (len(data["email"]) > 120 or not EMAIL_RE.match(data["email"])):
        errors.append("E-mail address is invalid.")
    if data["phone"] and not PHONE_RE.match(data["phone"]):
        errors.append("Phone must be 7-15 digits (spaces, + and - allowed).")
    return data, errors


def clean_subject(form):
    errors = []
    data = {
        "subject_code": _s(form, "subject_code").upper(),
        "subject_name": _s(form, "subject_name"),
        "dept_id": _int(_s(form, "dept_id"), "Department", errors, 1),
        "semester": _int(_s(form, "semester"), "Semester", errors, 1, 8),
        "credits": _int(_s(form, "credits"), "Credits", errors, 1, 6),
    }
    if not CODE_RE.match(data["subject_code"]):
        errors.append("Subject code must be 2-12 letters/digits (e.g. 23CS51).")
    if not (3 <= len(data["subject_name"]) <= 120):
        errors.append("Subject name must be 3-120 characters.")
    return data, errors


def clean_exam(form):
    errors = []
    data = {
        "subject_id": _int(_s(form, "subject_id"), "Subject", errors, 1),
        "exam_name": _s(form, "exam_name"),
        "exam_type": _s(form, "exam_type").upper(),
        "academic_year": _s(form, "academic_year"),
        "exam_date": _date(_s(form, "exam_date"), "Exam date", errors),
        "start_time": _time(_s(form, "start_time"), "Start time", errors),
        "end_time": _time(_s(form, "end_time"), "End time", errors),
    }
    if not (3 <= len(data["exam_name"]) <= 150):
        errors.append("Exam name must be 3-150 characters.")
    if data["exam_type"] not in EXAM_TYPES:
        errors.append("Exam type must be CIE, SEE or MAKEUP.")
    m = ACAD_YEAR_RE.match(data["academic_year"])
    if not m or (int(m.group(1)) + 1) % 100 != int(m.group(2)):
        errors.append("Academic year must look like 2026-27.")
    st, et = data["start_time"], data["end_time"]
    if st and et:
        if et <= st:
            errors.append("End time must be after start time.")
        else:
            minutes = (et.hour * 60 + et.minute) - (st.hour * 60 + st.minute)
            if minutes < 30 or minutes > 240:
                errors.append("Exam duration must be between 30 minutes and 4 hours.")
        if st < time(7, 0) or et > time(20, 0):
            errors.append("Exams must be scheduled between 07:00 and 20:00.")
    return data, errors


def clean_hall(form):
    errors = []
    data = {
        "hall_code": _s(form, "hall_code").upper(),
        "hall_name": _s(form, "hall_name"),
        "building": _s(form, "building"),
        "room_number": _s(form, "room_number").upper(),
        "floor_no": _int(_s(form, "floor_no") or "0", "Floor", errors, -2, 20),
        "num_rows": _int(_s(form, "num_rows"), "Rows", errors, 1, 26),
        "num_cols": _int(_s(form, "num_cols"), "Columns", errors, 1, 20),
        "is_active": 1 if form.get("is_active") else 0,
    }
    if not CODE_RE.match(data["hall_code"]):
        errors.append("Hall code must be 2-12 letters/digits (e.g. LH101).")
    if not (3 <= len(data["hall_name"]) <= 100):
        errors.append("Hall name must be 3-100 characters.")
    if not (2 <= len(data["building"]) <= 60):
        errors.append("Building must be 2-60 characters.")
    if not (1 <= len(data["room_number"]) <= 12):
        errors.append("Room number must be 1-12 characters.")
    return data, errors


def validate_new_password(pw, confirm):
    errors = []
    if len(pw) < 8:
        errors.append("Password must be at least 8 characters.")
    if not re.search(r"[A-Z]", pw) or not re.search(r"[a-z]", pw) or not re.search(r"\d", pw):
        errors.append("Password needs upper-case, lower-case and a digit.")
    if pw != confirm:
        errors.append("Passwords do not match.")
    return errors


def time_to_str(value):
    """MySQL TIME arrives as timedelta; return 'HH:MM'."""
    if value is None:
        return ""
    if isinstance(value, timedelta):
        total = int(value.total_seconds())
        return f"{total // 3600:02d}:{(total % 3600) // 60:02d}"
    if isinstance(value, time):
        return value.strftime("%H:%M")
    return str(value)[:5]
