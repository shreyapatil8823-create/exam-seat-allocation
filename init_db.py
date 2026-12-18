"""Create (or reset) the database from schema.sql + seed.sql without the mysql CLI.

Usage (PowerShell, venv active):
    python init_db.py                    # schema + seed into DB_NAME
    python init_db.py --no-seed          # schema only
    python init_db.py --create-app-user  # also CREATE USER DB_USER with DB_PASSWORD

Uses DB_ADMIN_USER / DB_ADMIN_PASSWORD (default root) from .env, because
creating databases, triggers and procedures needs elevated privileges.
WARNING: drops and recreates the target database.
"""
import argparse
import os
import re
import sys
from pathlib import Path

import mysql.connector
from dotenv import load_dotenv

BASE = Path(__file__).resolve().parent
DEFAULT_DB = "exam_seat_allocation"
_INLINE_COMMENT = re.compile(r"\s--\s.*$")


def split_statements(sql_text):
    """Yield statements, honouring MySQL `DELIMITER` directives."""
    delimiter, buf = ";", []
    for raw in sql_text.splitlines():
        line = raw.rstrip()
        stripped = line.strip()
        if not buf and (not stripped or stripped.startswith("--")):
            continue
        if stripped.upper().startswith("DELIMITER "):
            delimiter = stripped.split(None, 1)[1]
            continue
        if stripped.startswith("--"):
            continue
        m = _INLINE_COMMENT.search(line)
        if m and line[:m.start()].count("'") % 2 == 0:
            line = line[:m.start()].rstrip()
        buf.append(line)
        if line.endswith(delimiter):
            stmt = "\n".join(buf)[: -len(delimiter)].strip()
            buf = []
            if stmt:
                yield stmt
    tail = "\n".join(buf).strip()
    if tail:
        yield tail


def run_file(cur, path, db_name):
    text = path.read_text(encoding="utf-8")
    if db_name != DEFAULT_DB:
        text = text.replace(DEFAULT_DB, db_name)
    count = 0
    for stmt in split_statements(text):
        cur.execute(stmt)
        if cur.with_rows:
            cur.fetchall()
        count += 1
    return count


def init_database(db_name=None, seed=True, create_app_user=False, quiet=False):
    load_dotenv(BASE / ".env")
    db_name = db_name or os.getenv("DB_NAME", DEFAULT_DB)
    if not re.fullmatch(r"[A-Za-z0-9_]{1,64}", db_name):
        raise ValueError("Invalid database name")
    conn = mysql.connector.connect(
        host=os.getenv("DB_HOST", "127.0.0.1"),
        port=int(os.getenv("DB_PORT", "3306")),
        user=os.getenv("DB_ADMIN_USER", "root"),
        password=os.getenv("DB_ADMIN_PASSWORD", ""),
        autocommit=True,
    )
    cur = conn.cursor()
    try:
        n = run_file(cur, BASE / "schema.sql", db_name)
        if not quiet:
            print(f"schema.sql: {n} statements executed into `{db_name}`")
        if seed:
            n = run_file(cur, BASE / "seed.sql", db_name)
            if not quiet:
                print(f"seed.sql:   {n} statements executed")
        if create_app_user:
            user = os.getenv("DB_USER", "esa_app")
            pw = os.getenv("DB_PASSWORD", "")
            if not pw:
                raise SystemExit("Set DB_PASSWORD in .env before --create-app-user.")
            for host in ("localhost", "127.0.0.1"):
                cur.execute("CREATE USER IF NOT EXISTS %s@%s IDENTIFIED BY %s", (user, host, pw))
                cur.execute("ALTER USER %s@%s IDENTIFIED BY %s", (user, host, pw))
                cur.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE, EXECUTE ON `{db_name}`.* "
                            "TO %s@%s", (user, host))
            if not quiet:
                print(f"App user '{user}' ready with DML + EXECUTE on `{db_name}`.")
    finally:
        cur.close()
        conn.close()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--db-name", help="override DB_NAME")
    ap.add_argument("--no-seed", action="store_true", help="skip seed.sql")
    ap.add_argument("--create-app-user", action="store_true", help="create DB_USER/DB_PASSWORD")
    args = ap.parse_args()
    try:
        init_database(args.db_name, seed=not args.no_seed, create_app_user=args.create_app_user)
    except mysql.connector.Error as err:
        print(f"MySQL error: {err}", file=sys.stderr)
        sys.exit(1)
    print("Done.")


if __name__ == "__main__":
    main()
