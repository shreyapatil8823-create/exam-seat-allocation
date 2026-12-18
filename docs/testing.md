# Testing Plan & Test Cases

## 1. Strategy

| Level | What | How |
|---|---|---|
| Database | CHECK, UNIQUE, FK, triggers, procedure | Direct SQL in `tests/test_app.py` and the constraint demos at the end of `queries.sql` |
| Application | Routes, validation, auth, CSRF, allocation service | `pytest` with Flask's test client against a **real MySQL 8** database |
| Concurrency | Two allocations started at the same instant | Threaded test with a barrier (`test_concurrent_allocations_are_serialised`) |
| UI / print | Layout, responsive pages, A4 printing | Manual checklist (section 4) |

The automated suite creates a separate database **`exam_seat_allocation_test`** and rebuilds
it from `schema.sql` + `seed.sql` before **every** test, so tests never touch your demo data.

### Run the automated tests (PowerShell)

```powershell
# venv active, .env contains DB_ADMIN_USER / DB_ADMIN_PASSWORD (e.g. root)
python -m pytest -v
```

**Recorded result during development:** `37 passed` on MySQL 8.0.46 (Ubuntu), Python 3.13,
Flask 3.1, mysql-connector-python 26.10. The suite has not been executed on Windows by the
author of this package; run it once on your machine to confirm.

## 2. Test cases

| ID | Test case | Steps / input | Expected result | Automated test |
|---|---|---|---|---|
| TC01 | Successful login | admin / Admin@123 | Redirect to dashboard; default-password banner shown | `test_successful_login` |
| TC02 | Invalid login | admin / wrong | "Invalid username or password"; admin pages still redirect to login | `test_invalid_login` |
| TC03 | Unauthorized access | Open `/admin/...` without login | 302 → `/login` | `test_unauthorized_access_redirects_to_login` |
| TC04 | Role check | Student session opens `/admin/` | 403 Access denied | `test_student_cannot_open_admin_pages` |
| TC05 | Student login wrong password | 1XX23CS001 + wrong password | "Invalid USN or password" | `test_student_login_wrong_password` |
| TC06 | CSRF protection | POST login without token | 400, form rejected | `test_csrf_required` |
| TC07 | Change password | Valid current + strong new | Saved; banner disappears | `test_change_password` |
| TC08 | Add & edit student | Valid form, then rename | Row inserted, then updated | `test_add_and_edit_student` |
| TC09 | Duplicate USN | USN 1XX23CS001 again | "already exists"; still one row | `test_duplicate_usn_rejected` |
| TC10 | Invalid USN (app) | `CS-001` | "USN format is invalid"; no insert | `test_invalid_usn_rejected` |
| TC11 | Invalid USN (DB) | Direct INSERT `BADUSN` | MySQL error 3819 (CHECK) | `test_db_check_constraint_blocks_bad_usn` |
| TC12 | Delete enrolled student | Delete 1XX23CS001 | Refused (FK RESTRICT 1451) | `test_delete_enrolled_student_refused` |
| TC13 | Examination creation | 23IS52 on 23 Nov 09:30–12:30 | Exam created | `test_create_examination` |
| TC14 | Invalid exam time | 12:00 → 10:00 | "End time must be after start time" | `test_examination_end_before_start_rejected` |
| TC15 | Hall creation | 4 rows × 7 cols | 28 seats generated; last seat D7 | `test_hall_creation_generates_seats` |
| TC16 | Hall capacity validation | 30 rows × 25 cols | Both limits reported; nothing saved | `test_hall_capacity_validation` |
| TC17 | Successful allocation | 23CS51, all halls | 15/15 seated, distinct seats, consecutive USNs in different halls | `test_successful_allocation` |
| TC18 | Deterministic result | Allocate, then reallocate | Identical USN→seat mapping | `test_allocation_is_deterministic` |
| TC19 | Insufficient capacity | 23HS51 (40) in LH201 only (19 active) | FAILED, rolled back, 0 rows, failed run logged | `test_insufficient_capacity_rolls_back` |
| TC20 | Partial allocation | Same + "allow partial" | 19/40 seated, disabled seat D5 never used | `test_partial_allocation_when_allowed` |
| TC21 | Rollback keeps old data | Allocate 40, then failing reallocation | Original 40 allocations unchanged | `test_failed_reallocation_keeps_previous_allocations` |
| TC22 | Repeated allocation request | Allocate twice without confirm | Second refused; still 15 rows | `test_repeated_allocation_requires_confirmation` |
| TC23 | Empty enrollment list | Allocate 23EC52 | "No students are enrolled" | `test_empty_enrollment_list` |
| TC24 | Overlapping exams in same halls | Allocate 23CS51, 23IS51, 23EC51 | 40 rows, no seat shared by overlapping exams | `test_overlapping_exams_never_share_a_seat` |
| TC25 | Seat reuse blocked in DB | Direct INSERT of an occupied seat for overlapping exam | Trigger error | `test_trigger_blocks_seat_reuse_in_overlapping_exam` |
| TC26 | Student not enrolled | Direct INSERT for non-enrolled student | FK error 1452 | `test_student_not_enrolled_cannot_be_allocated` |
| TC27 | Duplicate seat, same exam | Two students on one seat | Error 1062 | `test_duplicate_seat_in_same_exam_rejected` |
| TC28 | Overlapping student exams | Enroll CSE student in 23EC51 | Trigger message, no insert | `test_overlapping_student_enrollment_rejected` |
| TC29 | Bulk enroll skips clashes | Enroll all CSE sem 5 in 23EC51 | 0 enrolled, 15 skipped with USNs listed | `test_bulk_enroll_skips_clashes` |
| TC30 | Reschedule allocated exam | UPDATE start_time | Trigger blocks | `test_reschedule_blocked_after_allocation` |
| TC31 | Clear allocations | Confirm clear | All rows removed, CLEAR run logged | `test_clear_allocations` |
| TC32 | Concurrent allocations | Two overlapping exams at once | Both succeed, 28 rows, zero shared seats | `test_concurrent_allocations_are_serialised` |
| TC33 | Search student by USN | `/admin/lookup?usn=1xx23cs001` | Student and hall shown (case-insensitive) | `test_admin_usn_lookup` |
| TC34 | Student portal & slip | Student logs in | Own seats visible; own slip 200; another student's slip 403 | `test_student_portal_and_slip` |
| TC35 | Hall seating plan | 23IS51 plan | USNs and the overlapping exam's seats shown; Print button | `test_hall_seating_plan_shows_usns` |
| TC36 | CSV export | Export 23CS51 | Header + 15 rows | `test_csv_export` |
| TC37 | Empty database | Schema only + one admin | Every admin page renders an empty state (200) | `test_empty_database_pages` |

## 3. Bugs found and fixed during testing

| Issue | Cause | Fix |
|---|---|---|
| Occasional HTTP 500 on `/static/js/app.js` while a page loaded | `before_request` looked up the logged-in user for **static files** too; parallel asset requests exhausted the 5-connection pool, and the exception handler referenced a non-existent `pooling.errors` attribute | Skip the user lookup for the `static` endpoint; catch `mysql.connector.errors.PoolError`; wait up to 5 s for a free pooled connection |
| CDN assets unavailable offline | Bootstrap / icons / Chart.js loaded from a CDN | Vendored into `static/vendor/` (only Google Fonts remain external, with system-font fallback) |
| Constraint demo C5 hit a trigger instead of the FK | Chosen exam overlapped another exam of that student | Demo now uses 23CS52 so error 1452 (composite FK) is shown |

## 4. Manual UI checklist

- [ ] Login page renders on a phone width (390 px) and desktop.
- [ ] Sidebar collapses to a menu button below 992 px.
- [ ] Tables filter instantly when typing in the search box.
- [ ] Delete buttons show a confirmation dialog.
- [ ] Allocation page shows a live "free seats vs students" capacity check when halls are ticked/unticked.
- [ ] Double-clicking "Allocate seats" sends only one request (button disables itself).
- [ ] Hall seating plan → Print: each hall on its own **A4 landscape** page in Chrome/Edge (enable "Background graphics" for colours).
- [ ] Seat slip prints on one A4 portrait page.
- [ ] Student-wise report → Print hides filters and the sidebar.
