
# Exam Seat Allocation System

A DBMS mini-project: a Flask + MySQL 8 web application that schedules examinations, enrolls
students and allocates exam-hall seats automatically — clash-free, transactional and reproducible —
with printable hall seating plans, seat slips, reports and a student portal.

| | |
|---|---|
| Backend | Python 3.10+ · Flask 3 · mysql-connector-python · Flask-WTF (CSRF) |
| Database | MySQL 8.0.16+ (InnoDB): constraints, triggers, stored procedure, views |
| Frontend | Jinja2 · Bootstrap 5 · Bootstrap Icons · Chart.js (all bundled in `static/vendor`) |
| Tests | pytest — 37 end-to-end tests against a real MySQL database |

> **Development credentials** (seeded): admin username **`admin`**, password **`Admin@123`**.
> Student portal sample (seed database): USN **`1XX23CS001`**, password **`Student@123`**.
> The app shows a warning banner until the default admin password is changed
> (sidebar → **Password**). Change it before any real use.

---

## Project structure

```
exam-seat-allocation/
├── app.py                  Flask app factory, error handlers, Jinja filters, dev server
├── config.py               Settings from environment variables (.env)
├── db.py                   Connection pool, query helpers, transactions, error messages
├── auth.py                 Login/logout, role decorators, change password
├── validators.py           Server-side form validation
├── allocation_service.py   Seat allocation algorithm (transaction + locking)
├── init_db.py              Creates DB from schema.sql + seed.sql without the mysql CLI
├── routes/
│   ├── common.py           Shared helpers
│   ├── dashboard.py        Dashboard
│   ├── masters.py          Departments, subjects, halls, seats
│   ├── students.py         Student CRUD + profile
│   ├── exams.py            Examinations + enrollments
│   ├── allocation.py       Allocation, history, reports, seating plan, USN lookup
│   └── portal.py           Student portal + seat slip
├── schema.sql              Tables, constraints, indexes, triggers, procedure, views
├── seed.sql                Sample data (4 depts, 40 students, 7 subjects, 4 halls, 6 exams)
├── queries.sql             19 demo queries + transaction & constraint demos
├── templates/              30 Jinja2 templates (base, pages, forms, print views, errors)
├── static/css/style.css    Design system + print styles
├── static/js/app.js        Validation, filters, confirmations, charts
├── static/vendor/          Bootstrap 5.3.3, Bootstrap Icons 1.11.3, Chart.js 4.4.1
├── tests/                  pytest suite (conftest.py, test_app.py)
├── docs/
│   ├── project_report.md   Full academic report
│   ├── er_diagram.md       ER diagram (Mermaid), relational schema, triggers
│   ├── viva_questions.md   33 viva questions with answers
│   └── testing.md          Test plan, 37 test cases, bugs fixed, UI checklist
├── requirements.txt
├── .env.example
└── .gitignore
```

---

## Setup on Windows 11 (step by step)

Commands marked **PowerShell** go in a PowerShell window (or the VS Code terminal, which is
PowerShell by default). Statements marked **MySQL Workbench** go in a Workbench query tab.

### 1. Install or verify Python

**PowerShell**
```powershell
python --version
```
You need **3.10 or newer**. If the command is not found, install Python from
<https://www.python.org/downloads/windows/> and **tick "Add python.exe to PATH"** on the first
installer screen. Close and reopen PowerShell afterwards.

### 2. Install MySQL Server and MySQL Workbench

1. Download **MySQL Installer for Windows** from <https://dev.mysql.com/downloads/installer/>.
2. Choose **Custom** (or *Developer Default*) and include **MySQL Server 8.x** and **MySQL Workbench**.
3. Keep port **3306**, choose *Use Strong Password Encryption*, and set a **root password** — write it down.
4. Leave "Configure MySQL Server as a Windows Service" ticked so it starts automatically.

Check the service is running — **PowerShell**:
```powershell
Get-Service *mysql*
```
Status should be `Running` (start it with `Start-Service MySQL80` if needed — run PowerShell as Administrator).

### 3. Create the project directory

Unzip `exam-seat-allocation.zip` to, for example, `C:\Projects\exam-seat-allocation`, then
**PowerShell**:
```powershell
cd C:\Projects\exam-seat-allocation
code .        # optional: open in VS Code
```

### 4. Create and activate a virtual environment

**PowerShell**
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```
Your prompt now starts with `(.venv)`.
If you see *"running scripts is disabled on this system"*, run once:
```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```
and activate again.

### 5. Install dependencies

**PowerShell** (venv active)
```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 6. Configure the `.env` file

**PowerShell**
```powershell
Copy-Item .env.example .env
python -c "import secrets; print(secrets.token_hex(32))"
notepad .env
```
Edit `.env`:

| Key | Value |
|---|---|
| `SECRET_KEY` | paste the random hex string printed above |
| `DB_USER` / `DB_PASSWORD` | the app's MySQL account — keep `esa_app` and choose a password |
| `DB_ADMIN_USER` / `DB_ADMIN_PASSWORD` | `root` and your root password (used only by `init_db.py` and tests) |
| `COLLEGE_NAME` | your college name (shown on pages and print-outs) |

Never commit `.env` — it is already in `.gitignore`.

### 7 & 8. Create the database, tables and sample data

Choose **one** option.

**Option A — one command (recommended). PowerShell:**
```powershell
python init_db.py --create-app-user
```
This runs `schema.sql` and `seed.sql` as root and creates the `esa_app` MySQL user with
`SELECT, INSERT, UPDATE, DELETE, EXECUTE` on the database only. Expected output:
```
schema.sql: 29 statements executed into `exam_seat_allocation`
seed.sql:   21 statements executed
App user 'esa_app' ready with DML + EXECUTE on `exam_seat_allocation`.
Done.
```

**Option B — MySQL Workbench.**
1. Connect to *Local instance MySQL80* as root.
2. *File → Open SQL Script →* `schema.sql` → click the ⚡ (Execute) button.
3. *File → Open SQL Script →* `seed.sql` → ⚡. The last result grid shows the row counts
   (4 departments, 40 students, 7 subjects, 4 halls, 104 seats, 6 exams, 95 enrollments).
4. Create the application user — **MySQL Workbench** (use the same password as `DB_PASSWORD` in `.env`):
```sql
CREATE USER 'esa_app'@'localhost' IDENTIFIED BY 'your-app-password';
GRANT SELECT, INSERT, UPDATE, DELETE, EXECUTE ON exam_seat_allocation.* TO 'esa_app'@'localhost';
```

> Re-running `schema.sql` / `init_db.py` **drops and recreates** the database (fresh demo data).

### 9. Run the Flask application

**PowerShell** (venv active)
```powershell
python app.py
```
You should see `Running on http://127.0.0.1:5000`. Leave this window open; press `Ctrl+C` to stop.

> The Flask built-in server is for **local development only**. For a real deployment use a WSGI
> server (e.g. `pip install waitress` then `waitress-serve --port=8000 app:app` on Windows) behind HTTPS, set `FLASK_DEBUG=0`
> and `SESSION_COOKIE_SECURE=1`.

### 10. Open the application

Browse to **<http://127.0.0.1:5000>** (Chrome or Edge recommended for printing).

### 11. Log in

- **Administrator** tab: `admin` / `Admin@123` → then change the password from the sidebar.
- **Student** tab: `1XX23CS001` / `Student@123` — after seats are allocated.
  The college-list importer generates a unique temporary password for each imported student;
  students must change it on first login.

### 12. Test the complete workflow (demo script for the viva)

1. **Dashboard** — 40 students, 6 exams, 4 halls, 103 available seats (one broken bench, D5 in LH201).
2. **Halls & Seats → LH201 → Seats** — see disabled seat D5; click any seat to toggle it.
3. **Examinations** — three papers on 16 Nov; DSP (10:30–13:30) *partially overlaps* the 09:30 papers.
4. **Enrollments → 23EC51 DSP → Enroll a group: CSE, sem 5** — all 15 skipped because they write
   DBMS at an overlapping time (trigger + application check).
5. **Seat Allocation → 23CS51** → Allocate → summary 15/15, spread over 4 halls.
6. Allocate **23IS51** and **23EC51** — they share the halls without sharing seats.
7. **Hall Seating Plan → 23IS51 → LH101** — alternating 23CS51 / 23IS51 seats → **Print**.
8. **Seat Allocation → 23HS51**, untick everything except **LH201** → Allocate → *Insufficient capacity*,
   nothing saved (rollback). Tick all halls → success 40/40.
9. Click Allocate again on 23HS51 → refused until **Confirm reallocation** is ticked.
10. **23EC52** → Allocate → "No students are enrolled".
11. **Allocation History** — SUCCESS / FAILED runs logged.
12. **Student-wise Report** → filter, **Export CSV**, **Print**.
13. **USN Lookup** → `1XX23CS001`; open the seat **Slip** and print.
14. Log out → **Student** tab → `1XX23CS001` + `Student@123` (seed data) → seats, timetable, slip.
15. In Workbench run queries from `queries.sql` (place the cursor in a query, `Ctrl+Enter`).

### 13. Run the automated tests (optional)

**PowerShell** (venv active, `DB_ADMIN_*` set in `.env`)
```powershell
python -m pytest -v
```
Tests use a separate database `exam_seat_allocation_test` and never touch your demo data.

---

## Troubleshooting

| Symptom | Fix |
|---|---|
| `python` opens the Microsoft Store | Install Python from python.org with "Add to PATH"; or disable *App execution aliases* for python in Windows Settings. |
| `Activate.ps1 cannot be loaded` | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` |
| `ModuleNotFoundError: No module named 'flask'` | The venv is not active — run `.\.venv\Scripts\Activate.ps1`, then `pip install -r requirements.txt`. |
| `2003 Can't connect to MySQL server on '127.0.0.1:3306'` | MySQL service stopped: `Start-Service MySQL80` (admin PowerShell) or start it from *services.msc*. Check `DB_PORT`. |
| `1045 Access denied for user 'esa_app'` | Password in `.env` differs from the MySQL user, or the user was never created — rerun `python init_db.py --create-app-user`. |
| `1045 Access denied for user 'root'` in `init_db.py` | Set `DB_ADMIN_PASSWORD` in `.env` to your root password. |
| `1049 Unknown database 'exam_seat_allocation'` | Run step 7 (`init_db.py` or `schema.sql`). |
| Error 1419 / "You do not have the SUPER privilege" when creating triggers | Run `schema.sql` as **root**, not as `esa_app`. |
| Web page shows "The database server could not be reached" | Same causes as 2003/1045 — check MySQL and `.env`, then restart `python app.py`. |
| `OSError: [WinError 10048]` / port 5000 in use | Another program uses port 5000. Find it: `netstat -ano | findstr :5000`, stop it (`Stop-Process -Id <PID>`), or change `port=5000` at the bottom of `app.py`. |
| "Your form session expired" (HTTP 400) | The CSRF token is stale (e.g. server restarted without `SECRET_KEY`). Refresh the page; set `SECRET_KEY` in `.env`. |
| Logged out after every restart | `SECRET_KEY` missing in `.env` — a random key is generated per run. |
| CHECK constraints not enforced | MySQL older than 8.0.16 — upgrade MySQL. |
| Print shows no colours | In the print dialog enable **More settings → Background graphics**. |
| `pip install mysql-connector-python` fails | Upgrade pip (`python -m pip install --upgrade pip`) and retry; ensure 64-bit Python. |

---

## Security notes

- Passwords hashed with Werkzeug PBKDF2-SHA256; login timing equalised for unknown users.
- Session cookies are HttpOnly, SameSite=Lax, 2-hour lifetime; session cleared on login.
- Every POST form carries a CSRF token (Flask-WTF).
- All SQL uses parameter placeholders — no string concatenation of user input.
- Admin routes require the admin role; students can only open their own slips (403 otherwise).
- The app connects as a least-privilege MySQL user (no DDL rights).
- Secrets live in `.env` (git-ignored). Change the seeded admin password before real use.

## What was verified

- `schema.sql`, `seed.sql`, every query in `queries.sql` and all constraint demos executed on
  MySQL 8.0.46.
- 37/37 pytest tests pass (Linux, Python 3.13). Pages rendered and printed (A4) in headless Chromium.
- **Not verified by the author on Windows 11** — the steps above use standard Windows commands, but
  run `python -m pytest` once on your machine to confirm.


## Import the real V-semester college student list

The project includes `data/V Sem Student List.xlsx` and `import_college_students.py`.
The importer reads sections A-D, skips rows marked **Not Registered**, and imports the
registered CSE students as semester 5 while preserving each section. The Excel file does
not contain DOB values, so DOB is optional and student portal login uses USN + an
individual temporary password instead.

1. Back up the database before changing its schema.
2. Activate the project virtual environment and install dependencies: `pip install -r requirements.txt`.
3. Confirm `.env` points to `exam_seat_allocation`, set `DB_ADMIN_USER` / `DB_ADMIN_PASSWORD` to the MySQL account with ALTER permission (usually root), and make sure MySQL is running.
4. Run: `python import_college_students.py "data/V Sem Student List.xlsx"`.
5. The script adds the required columns if missing, imports the registered students, and
   creates individual temporary passwords. It writes a private
   `student_initial_credentials_YYYYMMDD_HHMMSS.csv` file in the project folder.
6. Find a student's USN in that CSV and give only that student their temporary password.
   Students must change it after their first login. Keep the CSV private.
7. Verify with `SELECT COUNT(*) FROM students WHERE dept_id = 1 AND semester = 5;`
   and `SELECT usn, full_name, section FROM students WHERE usn = '1JB24CS179';`.

The importer does not delete existing rows or related enrollment/allocation records.
Existing sample students without a password also receive an individual temporary password
when the importer first runs. Re-running the importer preserves existing password hashes;
keep the generated credentials CSV safely.
