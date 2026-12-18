"""MySQL connection layer.

* One pooled connection per request, stored on flask.g and returned in teardown.
* Connections run in autocommit mode; multi-statement work uses `transaction()`,
  which issues START TRANSACTION / COMMIT / ROLLBACK explicitly.
* Every helper takes a parameter tuple - SQL is never built from user input.
"""
import time
from contextlib import contextmanager

import mysql.connector
from mysql.connector import errorcode, pooling
from flask import current_app, g

_pool = None


class DatabaseUnavailable(Exception):
    """Raised when MySQL cannot be reached."""


def _get_pool():
    global _pool
    if _pool is None:
        cfg = current_app.config
        try:
            _pool = pooling.MySQLConnectionPool(
                pool_name="esa_pool",
                pool_size=cfg["DB_POOL_SIZE"],
                pool_reset_session=True,
                host=cfg["DB_HOST"],
                port=cfg["DB_PORT"],
                user=cfg["DB_USER"],
                password=cfg["DB_PASSWORD"],
                database=cfg["DB_NAME"],
                charset="utf8mb4",
                collation="utf8mb4_0900_ai_ci",
                autocommit=True,
                time_zone="+05:30",
            )
        except mysql.connector.Error as err:
            current_app.logger.error("MySQL pool creation failed: %s", err)
            raise DatabaseUnavailable(str(err)) from err
    return _pool


def reset_pool():
    """Drop the pool (used by tests that recreate the database)."""
    global _pool
    _pool = None


def get_db():
    if "db" not in g:
        pool = _get_pool()
        deadline = time.monotonic() + 5          # wait up to 5 s for a free connection
        while True:
            try:
                conn = pool.get_connection()
                break
            except mysql.connector.errors.PoolError as err:
                if time.monotonic() > deadline:
                    raise DatabaseUnavailable("Connection pool exhausted, retry shortly.") from err
                time.sleep(0.05)
            except mysql.connector.Error as err:
                raise DatabaseUnavailable(str(err)) from err
        conn.autocommit = True  # session reset may restore server default
        g.db = conn
    return g.db


def close_db(_exc=None):
    conn = g.pop("db", None)
    if conn is not None:
        try:
            if conn.in_transaction:
                conn.rollback()
        except mysql.connector.Error:
            pass
        conn.close()  # returns pooled connection to the pool


def query_all(sql, params=()):
    cur = get_db().cursor(dictionary=True)
    try:
        cur.execute(sql, params)
        return cur.fetchall()
    finally:
        cur.close()


def query_one(sql, params=()):
    rows = query_all(sql, params)
    return rows[0] if rows else None


def scalar(sql, params=()):
    cur = get_db().cursor()
    try:
        cur.execute(sql, params)
        row = cur.fetchone()
        return row[0] if row else None
    finally:
        cur.close()


def execute(sql, params=()):
    """Run one write statement (autocommitted). Returns (lastrowid, rowcount)."""
    cur = get_db().cursor()
    try:
        cur.execute(sql, params)
        return cur.lastrowid, cur.rowcount
    finally:
        cur.close()


@contextmanager
def transaction():
    """START TRANSACTION ... COMMIT, or ROLLBACK on any exception."""
    conn = get_db()
    conn.start_transaction()
    cur = conn.cursor(dictionary=True)
    try:
        yield cur
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()


def placeholders(n):
    """'%s, %s, ...' for IN-lists. Only the COUNT is interpolated, never values."""
    return ", ".join(["%s"] * n)


def friendly_error(err):
    """Translate MySQL errors into messages suitable for flash()."""
    if not isinstance(err, mysql.connector.Error):
        return "Unexpected error. Please try again."
    if err.sqlstate == "45000":           # SIGNAL from a trigger / procedure
        return err.msg
    code = err.errno
    if code == errorcode.ER_DUP_ENTRY:
        return "Duplicate value: a record with the same unique key already exists."
    if code in (errorcode.ER_ROW_IS_REFERENCED, errorcode.ER_ROW_IS_REFERENCED_2):
        return "Cannot delete: other records depend on this one (referential integrity)."
    if code in (errorcode.ER_NO_REFERENCED_ROW, errorcode.ER_NO_REFERENCED_ROW_2):
        return "Invalid reference: the related record does not exist."
    if code == 3819:                      # ER_CHECK_CONSTRAINT_VIOLATED
        return "Value rejected by a CHECK constraint: " + err.msg
    if code == errorcode.ER_DATA_TOO_LONG:
        return "A value is too long for its field."
    if code == errorcode.ER_LOCK_DEADLOCK:
        return "Concurrent update detected; the operation was rolled back. Please retry."
    if code == errorcode.ER_LOCK_WAIT_TIMEOUT:
        return "Database is busy; the operation timed out and was rolled back."
    return "Database error (%s). The operation was rolled back." % code
