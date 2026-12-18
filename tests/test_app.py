"""End-to-end tests: Flask test client + real MySQL (see conftest.py)."""
import threading

import mysql.connector
import pytest

ALL_HALLS = ("LH101", "LH102", "LH201", "SH01")


def allocate(client, sql, code, halls=ALL_HALLS, **opts):
    data = {"hall_ids": [str(h) for h in sql.hall_ids(*halls)]}
    if opts.get("reallocate"):
        data["confirm_reallocate"] = "1"
    if opts.get("partial"):
        data["allow_partial"] = "1"
    return client.post(f"/admin/allocation/{sql.exam_id(code)}/run", data=data,
                       follow_redirects=True)


def alloc_count(sql, code):
    return sql.val("SELECT COUNT(*) FROM seat_allocations WHERE exam_id = %s", (sql.exam_id(code),))


# ------------------------------------------------------------------ auth
def test_successful_login(client):
    r = client.post("/login?tab=admin", data={"username": "admin", "password": "Admin@123"},
                    follow_redirects=True)
    assert r.status_code == 200
    assert b"Dashboard" in r.data
    assert b"default development password" in r.data  # must_change_password banner


def test_invalid_login(client):
    r = client.post("/login?tab=admin", data={"username": "admin", "password": "wrong"},
                    follow_redirects=True)
    assert b"Invalid username or password" in r.data
    r = client.get("/admin/")
    assert r.status_code == 302 and "/login" in r.location


def test_unauthorized_access_redirects_to_login(client):
    for url in ("/admin/", "/admin/students/", "/admin/allocation", "/admin/reports/seating"):
        r = client.get(url)
        assert r.status_code == 302 and "/login" in r.location


def test_student_cannot_open_admin_pages(client):
    r = client.post("/login?tab=student",
                    data={"usn": "1xx23cs001", "password": "Student@123"})
    assert r.status_code == 302 and r.location.endswith("/student/")
    assert client.get("/admin/").status_code == 403
    assert client.get("/admin/students/").status_code == 403


def test_student_login_wrong_password(client):
    r = client.post("/login?tab=student", data={"usn": "1XX23CS001", "password": "WrongPass123"},
                    follow_redirects=True)
    assert b"Invalid USN or password" in r.data


def test_csrf_required(csrf_app):
    c = csrf_app.test_client()
    r = c.post("/login?tab=admin", data={"username": "admin", "password": "Admin@123"})
    assert r.status_code == 400


def test_change_password(admin, sql):
    r = admin.post("/admin/change-password", data={
        "current_password": "Admin@123", "new_password": "NewPass#2026",
        "confirm_password": "NewPass#2026"}, follow_redirects=True)
    assert b"Password changed" in r.data
    assert sql.val("SELECT must_change_password FROM admin_users WHERE username='admin'") == 0


# ------------------------------------------------------------------ students
def _student_form(**kw):
    data = {"usn": "1XX23CS099", "full_name": "Test Student", "dept_id": "1", "semester": "5",
            "date_of_birth": "2005-06-01", "email": "test099@students.example.edu", "phone": "9876543210"}
    data.update(kw)
    return data


def test_add_and_edit_student(admin, sql):
    r = admin.post("/admin/students/new", data=_student_form(), follow_redirects=True)
    assert b"1XX23CS099 added" in r.data
    sid = sql.val("SELECT student_id FROM students WHERE usn='1XX23CS099'")
    r = admin.post(f"/admin/students/{sid}/edit", data=_student_form(full_name="Renamed Student"),
                   follow_redirects=True)
    assert b"updated" in r.data
    assert sql.val("SELECT full_name FROM students WHERE student_id=%s", (sid,)) == "Renamed Student"


def test_duplicate_usn_rejected(admin, sql):
    r = admin.post("/admin/students/new", data=_student_form(usn="1XX23CS001", email=""),
                   follow_redirects=True)
    assert b"already exists" in r.data
    assert sql.val("SELECT COUNT(*) FROM students WHERE usn='1XX23CS001'") == 1


def test_invalid_usn_rejected(admin, sql):
    before = sql.val("SELECT COUNT(*) FROM students")
    r = admin.post("/admin/students/new", data=_student_form(usn="CS-001"), follow_redirects=True)
    assert b"USN format is invalid" in r.data
    assert sql.val("SELECT COUNT(*) FROM students") == before


def test_db_check_constraint_blocks_bad_usn(sql):
    with pytest.raises(mysql.connector.Error) as exc:
        sql.run("INSERT INTO students (usn, full_name, dept_id, semester, date_of_birth) "
                "VALUES ('BADUSN', 'X Y', 1, 5, '2005-01-01')")
    assert exc.value.errno == 3819


def test_delete_enrolled_student_refused(admin, sql):
    sid = sql.val("SELECT student_id FROM students WHERE usn='1XX23CS001'")
    r = admin.post(f"/admin/students/{sid}/delete", follow_redirects=True)
    assert b"enrolled in examinations" in r.data
    assert sql.val("SELECT COUNT(*) FROM students WHERE student_id=%s", (sid,)) == 1


# ------------------------------------------------------------------ exams & halls
def test_create_examination(admin, sql):
    sub = sql.val("SELECT subject_id FROM subjects WHERE subject_code='23IS52'")
    r = admin.post("/admin/examinations/new", data={
        "subject_id": sub, "exam_name": "SEE Nov 2026 - Web Technologies", "exam_type": "SEE",
        "academic_year": "2026-27", "exam_date": "2026-11-23", "start_time": "09:30",
        "end_time": "12:30"}, follow_redirects=True)
    assert b"Examination scheduled" in r.data
    assert sql.val("SELECT COUNT(*) FROM examinations WHERE subject_id=%s", (sub,)) == 1


def test_examination_end_before_start_rejected(admin, sql):
    before = sql.val("SELECT COUNT(*) FROM examinations")
    r = admin.post("/admin/examinations/new", data={
        "subject_id": 1, "exam_name": "Bad exam", "exam_type": "SEE", "academic_year": "2026-27",
        "exam_date": "2026-11-25", "start_time": "12:00", "end_time": "10:00"}, follow_redirects=True)
    assert b"End time must be after start time" in r.data
    assert sql.val("SELECT COUNT(*) FROM examinations") == before


def test_hall_creation_generates_seats(admin, sql):
    r = admin.post("/admin/halls/new", data={
        "hall_code": "LH301", "hall_name": "Lecture Hall 301", "building": "Academic Block A",
        "room_number": "301", "floor_no": "3", "num_rows": "4", "num_cols": "7", "is_active": "1"},
        follow_redirects=True)
    assert b"28 seats" in r.data
    hid = sql.val("SELECT hall_id FROM exam_halls WHERE hall_code='LH301'")
    assert sql.val("SELECT capacity FROM exam_halls WHERE hall_id=%s", (hid,)) == 28
    assert sql.val("SELECT COUNT(*) FROM seats WHERE hall_id=%s", (hid,)) == 28
    assert sql.val("SELECT seat_label FROM seats WHERE hall_id=%s AND seat_no=28", (hid,)) == "D7"


def test_hall_capacity_validation(admin, sql):
    r = admin.post("/admin/halls/new", data={
        "hall_code": "BIG1", "hall_name": "Too big", "building": "Block Z", "room_number": "1",
        "num_rows": "30", "num_cols": "25"}, follow_redirects=True)
    assert b"Rows must be between 1 and 26" in r.data
    assert b"Columns must be between 1 and 20" in r.data
    assert sql.val("SELECT COUNT(*) FROM exam_halls WHERE hall_code='BIG1'") == 0


# ------------------------------------------------------------------ allocation
def test_successful_allocation(admin, sql):
    r = allocate(admin, sql, "23CS51")
    assert b"Allocation completed" in r.data
    assert alloc_count(sql, "23CS51") == 15
    # distinct seats, every enrolled student seated
    assert sql.val("SELECT COUNT(DISTINCT seat_id) FROM seat_allocations WHERE exam_id=%s",
                   (sql.exam_id("23CS51"),)) == 15
    assert sql.one("SELECT * FROM v_exam_allocation_status WHERE subject_code='23CS51'")[
        "allocation_status"] == "COMPLETE"
    # round-robin spreads consecutive USNs over the 4 halls
    halls = sql.all("SELECT hall_code FROM v_allocation_details WHERE subject_code='23CS51' "
                    "ORDER BY usn LIMIT 4")
    assert [h["hall_code"] for h in halls] == ["LH101", "LH102", "LH201", "SH01"]


def test_allocation_is_deterministic(admin, sql):
    allocate(admin, sql, "23HS51")
    first = sql.all("SELECT usn, seat_id FROM v_allocation_details WHERE subject_code='23HS51' ORDER BY usn")
    allocate(admin, sql, "23HS51", reallocate=True)
    second = sql.all("SELECT usn, seat_id FROM v_allocation_details WHERE subject_code='23HS51' ORDER BY usn")
    assert first == second and len(first) == 40


def test_insufficient_capacity_rolls_back(admin, sql):
    r = allocate(admin, sql, "23HS51", halls=("LH201",))   # 40 students, 19 active seats
    assert b"Insufficient capacity" in r.data
    assert alloc_count(sql, "23HS51") == 0
    run = sql.one("SELECT * FROM allocation_runs ORDER BY run_id DESC LIMIT 1")
    assert run["status"] == "FAILED" and run["allocated_count"] == 0


def test_partial_allocation_when_allowed(admin, sql):
    r = allocate(admin, sql, "23HS51", halls=("LH201",), partial=True)
    assert b"Allocated 19 of 40" in r.data
    assert alloc_count(sql, "23HS51") == 19   # D5 is a disabled seat
    assert sql.val("SELECT COUNT(*) FROM seat_allocations sa JOIN seats s ON s.seat_id=sa.seat_id "
                   "WHERE s.is_active = FALSE") == 0


def test_failed_reallocation_keeps_previous_allocations(admin, sql):
    allocate(admin, sql, "23HS51")
    before = sql.all("SELECT student_id, seat_id FROM seat_allocations WHERE exam_id=%s ORDER BY student_id",
                     (sql.exam_id("23HS51"),))
    r = allocate(admin, sql, "23HS51", halls=("LH201",), reallocate=True)
    assert b"rolled back" in r.data
    after = sql.all("SELECT student_id, seat_id FROM seat_allocations WHERE exam_id=%s ORDER BY student_id",
                    (sql.exam_id("23HS51"),))
    assert before == after and len(after) == 40   # DELETE inside the transaction was undone


def test_repeated_allocation_requires_confirmation(admin, sql):
    allocate(admin, sql, "23CS51")
    r = allocate(admin, sql, "23CS51")
    assert b"already has 15 allocations" in r.data
    assert alloc_count(sql, "23CS51") == 15


def test_empty_enrollment_list(admin, sql):
    r = allocate(admin, sql, "23EC52")
    assert b"No students are enrolled" in r.data
    assert alloc_count(sql, "23EC52") == 0


def test_overlapping_exams_never_share_a_seat(admin, sql):
    for code in ("23CS51", "23IS51", "23EC51"):          # all overlap on 16 Nov
        allocate(admin, sql, code)
    assert sql.val("""
        SELECT COUNT(*) FROM seat_allocations a JOIN seat_allocations b
          ON a.seat_id = b.seat_id AND a.exam_id < b.exam_id
        JOIN examinations ea ON ea.exam_id = a.exam_id
        JOIN examinations eb ON eb.exam_id = b.exam_id
        WHERE ea.exam_date = eb.exam_date AND ea.start_time < eb.end_time AND ea.end_time > eb.start_time
    """) == 0
    assert sql.val("SELECT COUNT(*) FROM seat_allocations") == 40


def test_trigger_blocks_seat_reuse_in_overlapping_exam(admin, sql):
    allocate(admin, sql, "23CS51")
    seat = sql.val("SELECT seat_id FROM seat_allocations WHERE exam_id=%s LIMIT 1", (sql.exam_id("23CS51"),))
    is_student = sql.val("SELECT student_id FROM students WHERE usn='1XX23IS001'")
    with pytest.raises(mysql.connector.Error) as exc:
        sql.run("INSERT INTO seat_allocations (exam_id, student_id, seat_id) VALUES (%s, %s, %s)",
                (sql.exam_id("23IS51"), is_student, seat))
    assert "overlapping examination" in exc.value.msg


def test_student_not_enrolled_cannot_be_allocated(sql):
    ec_student = sql.val("SELECT student_id FROM students WHERE usn='1XX23EC001'")
    seat = sql.val("SELECT MIN(seat_id) FROM seats")
    with pytest.raises(mysql.connector.Error) as exc:
        sql.run("INSERT INTO seat_allocations (exam_id, student_id, seat_id) VALUES (%s, %s, %s)",
                (sql.exam_id("23CS51"), ec_student, seat))
    assert exc.value.errno in (1452, 1216)   # composite FK -> exam_enrollments


def test_duplicate_seat_in_same_exam_rejected(admin, sql):
    allocate(admin, sql, "23CS51")
    exam = sql.exam_id("23CS51")
    rows = sql.all("SELECT student_id, seat_id FROM seat_allocations WHERE exam_id=%s LIMIT 2", (exam,))
    sql.run("DELETE FROM seat_allocations WHERE exam_id=%s AND student_id=%s", (exam, rows[1]["student_id"]))
    with pytest.raises(mysql.connector.Error) as exc:
        sql.run("INSERT INTO seat_allocations (exam_id, student_id, seat_id) VALUES (%s, %s, %s)",
                (exam, rows[1]["student_id"], rows[0]["seat_id"]))
    assert exc.value.errno == 1062


def test_overlapping_student_enrollment_rejected(admin, sql):
    exam = sql.exam_id("23EC51")   # 10:30-13:30 overlaps 23CS51 (09:30-12:30)
    r = admin.post(f"/admin/enrollments/{exam}/add", data={"usn": "1XX23CS001"}, follow_redirects=True)
    assert b"overlaps this time slot" in r.data
    assert sql.val("SELECT COUNT(*) FROM exam_enrollments ee JOIN students st ON st.student_id=ee.student_id "
                   "WHERE ee.exam_id=%s AND st.usn='1XX23CS001'", (exam,)) == 0


def test_bulk_enroll_skips_clashes(admin, sql):
    exam = sql.exam_id("23EC51")
    r = admin.post(f"/admin/enrollments/{exam}/bulk", data={"dept_id": "1", "semester": "5"},
                   follow_redirects=True)
    assert b"Enrolled 0 student" in r.data and b"Skipped 15" in r.data


def test_reschedule_blocked_after_allocation(admin, sql):
    allocate(admin, sql, "23CS51")
    with pytest.raises(mysql.connector.Error) as exc:
        sql.run("UPDATE examinations SET start_time='10:00:00' WHERE exam_id=%s", (sql.exam_id("23CS51"),))
    assert "Clear seat allocations" in exc.value.msg


def test_clear_allocations(admin, sql):
    allocate(admin, sql, "23CS51")
    r = admin.post(f"/admin/allocation/{sql.exam_id('23CS51')}/clear", data={"confirm_clear": "1"},
                   follow_redirects=True)
    assert b"Cleared 15 allocations" in r.data
    assert alloc_count(sql, "23CS51") == 0


def test_concurrent_allocations_are_serialised(app, sql):
    """Two overlapping exams allocated at the same time must not share seats."""
    results = {}
    hall_ids = [str(h) for h in sql.hall_ids(*ALL_HALLS)]
    exam_ids = {code: sql.exam_id(code) for code in ("23CS51", "23IS51")}
    barrier = threading.Barrier(2)

    def worker(code):
        c = app.test_client()
        c.post("/login?tab=admin", data={"username": "admin", "password": "Admin@123"})
        barrier.wait()
        r = c.post(f"/admin/allocation/{exam_ids[code]}/run", data={"hall_ids": hall_ids})
        results[code] = r.status_code

    threads = [threading.Thread(target=worker, args=(c,)) for c in ("23CS51", "23IS51")]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert results == {"23CS51": 302, "23IS51": 302}
    assert sql.val("SELECT COUNT(*) FROM seat_allocations") == 28
    assert sql.val("SELECT COUNT(*) - COUNT(DISTINCT seat_id) FROM seat_allocations") == 0


# ------------------------------------------------------------------ lookup & reports
def test_admin_usn_lookup(admin, sql):
    allocate(admin, sql, "23CS51")
    r = admin.get("/admin/lookup?usn=1xx23cs001")
    assert r.status_code == 200 and b"Aarav Menon" in r.data and b"LH101" in r.data


def test_student_portal_and_slip(client, sql, app):
    c2 = app.test_client()
    c2.post("/login?tab=admin", data={"username": "admin", "password": "Admin@123"})
    allocate(c2, sql, "23CS51")
    client.post("/login?tab=student", data={"usn": "1XX23CS001", "password": "Student@123"})
    r = client.get("/student/")
    assert b"Database Management Systems" in r.data and b"Seat" in r.data
    sid = sql.val("SELECT student_id FROM students WHERE usn='1XX23CS001'")
    other = sql.val("SELECT student_id FROM students WHERE usn='1XX23CS002'")
    exam = sql.exam_id("23CS51")
    assert client.get(f"/slip/{exam}/{sid}").status_code == 200
    assert client.get(f"/slip/{exam}/{other}").status_code == 403     # cannot view others
    assert client.get("/student/timetable").status_code == 200


def test_hall_seating_plan_shows_usns(admin, sql):
    allocate(admin, sql, "23CS51")
    allocate(admin, sql, "23IS51")
    r = admin.get(f"/admin/reports/seating?exam_id={sql.exam_id('23IS51')}")
    assert r.status_code == 200
    assert b"1XX23IS001" in r.data and b"23CS51" in r.data   # other exam shown in shared halls
    assert b"Print" in r.data


def test_csv_export(admin, sql):
    allocate(admin, sql, "23CS51")
    r = admin.get(f"/admin/reports/allocations.csv?exam_id={sql.exam_id('23CS51')}")
    assert r.mimetype == "text/csv"
    assert len(r.data.decode("utf-8-sig").strip().splitlines()) == 16


def test_empty_database_pages(empty_db):
    from conftest import TEST_DB, _admin_creds, _make_app  # noqa: F401
    import mysql.connector as mc
    from werkzeug.security import generate_password_hash
    conn = mc.connect(database=TEST_DB, autocommit=True, **_admin_creds())
    cur = conn.cursor()
    cur.execute("INSERT INTO admin_users (username, password_hash, full_name) VALUES (%s, %s, %s)",
                ("admin", generate_password_hash("Admin@123", method="pbkdf2:sha256"), "Admin"))
    conn.close()
    c = _make_app().test_client()
    c.post("/login?tab=admin", data={"username": "admin", "password": "Admin@123"})
    for url in ("/admin/", "/admin/students/", "/admin/halls", "/admin/examinations",
                "/admin/allocation", "/admin/reports/allocations", "/admin/reports/seating",
                "/admin/enrollments", "/admin/allocation/history"):
        r = c.get(url)
        assert r.status_code == 200, url
    assert b"No students found" in c.get("/admin/students/").data
