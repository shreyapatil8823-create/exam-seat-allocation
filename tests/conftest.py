"""Pytest fixtures. Tests run against a REAL MySQL server using a throw-away
database `exam_seat_allocation_test`, recreated from schema.sql + seed.sql
for every test. Credentials come from DB_ADMIN_USER / DB_ADMIN_PASSWORD in .env.
"""
import os
import sys
from pathlib import Path

import mysql.connector
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env")

import db as db_module  # noqa: E402
from app import create_app  # noqa: E402
from werkzeug.security import generate_password_hash  # noqa: E402
from init_db import init_database  # noqa: E402

TEST_DB = "exam_seat_allocation_test"


def _admin_creds():
    return {
        "host": os.getenv("DB_HOST", "127.0.0.1"),
        "port": int(os.getenv("DB_PORT", "3306")),
        "user": os.getenv("DB_ADMIN_USER", "root"),
        "password": os.getenv("DB_ADMIN_PASSWORD", ""),
    }


def _make_app(csrf=False):
    creds = _admin_creds()
    db_module.reset_pool()
    return create_app({
        "TESTING": True,
        "WTF_CSRF_ENABLED": csrf,
        "SECRET_KEY": "test-secret",
        "DB_HOST": creds["host"], "DB_PORT": creds["port"],
        "DB_USER": creds["user"], "DB_PASSWORD": creds["password"],
        "DB_NAME": TEST_DB, "DB_POOL_SIZE": 8,
    })


@pytest.fixture()
def seeded():
    init_database(TEST_DB, seed=True, quiet=True)
    conn = mysql.connector.connect(database=TEST_DB, autocommit=True, **_admin_creds())
    cur = conn.cursor()
    cur.execute("UPDATE students SET password_hash=%s, must_change_password=FALSE",
                (generate_password_hash("Student@123", method="pbkdf2:sha256"),))
    cur.close()
    conn.close()
    yield
    db_module.reset_pool()


@pytest.fixture()
def empty_db():
    init_database(TEST_DB, seed=False, quiet=True)
    yield
    db_module.reset_pool()


@pytest.fixture()
def app(seeded):
    return _make_app()


@pytest.fixture()
def csrf_app(seeded):
    return _make_app(csrf=True)


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def admin(client):
    r = client.post("/login?tab=admin", data={"username": "admin", "password": "Admin@123"})
    assert r.status_code == 302
    return client


@pytest.fixture()
def sql():
    """Direct SQL helper on the test database (bypasses the app)."""
    conn = mysql.connector.connect(database=TEST_DB, autocommit=True, **_admin_creds())

    class Helper:
        connection = conn

        def all(self, q, p=()):
            cur = conn.cursor(dictionary=True)
            cur.execute(q, p)
            rows = cur.fetchall()
            cur.close()
            return rows

        def one(self, q, p=()):
            rows = self.all(q, p)
            return rows[0] if rows else None

        def val(self, q, p=()):
            cur = conn.cursor()
            cur.execute(q, p)
            row = cur.fetchone()
            cur.close()
            return row[0] if row else None

        def run(self, q, p=()):
            cur = conn.cursor()
            cur.execute(q, p)
            cur.close()

        def exam_id(self, code):
            return self.val("SELECT e.exam_id FROM examinations e JOIN subjects s "
                            "ON s.subject_id = e.subject_id WHERE s.subject_code = %s", (code,))

        def hall_ids(self, *codes):
            return [self.val("SELECT hall_id FROM exam_halls WHERE hall_code = %s", (c,)) for c in codes]

    yield Helper()
    conn.close()
