"""
db.py — PostgreSQL access layer.

Two tables:
  omr_counters        one row per (paper_type, year); tracks the last
                       number issued so numbering stays globally sequential
                       across every school/call, forever.
  omr_generation_log  one row per PDF actually generated: the full OMR
                       code, school, grade, set number, and the exact
                       timestamp it was generated — the audit trail.
"""

import time
import psycopg2
from contextlib import contextmanager

from config import DB_CONFIG


def _connect():
    return psycopg2.connect(**DB_CONFIG)


def wait_for_db(timeout=30, interval=1.5):
    """Blocks until Postgres accepts connections (useful on container startup,
    since the db container may not be ready the instant the app container is)."""
    deadline = time.time() + timeout
    last_err = None
    while time.time() < deadline:
        try:
            conn = _connect()
            conn.close()
            return
        except psycopg2.OperationalError as e:
            last_err = e
            time.sleep(interval)
    raise RuntimeError(f"Postgres not reachable after {timeout}s: {last_err}")


def init_db():
    """Creates the required tables if they don't already exist. Safe to call
    every time the app starts."""
    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS omr_counters (
                    paper_type   TEXT NOT NULL,
                    year         INTEGER NOT NULL,
                    last_number  INTEGER NOT NULL,
                    PRIMARY KEY (paper_type, year)
                );
                """
            )
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS omr_generation_log (
                    id            BIGSERIAL PRIMARY KEY,
                    paper_type    TEXT NOT NULL,
                    school_code   TEXT NOT NULL,
                    grade         TEXT,
                    omr_no        TEXT NOT NULL UNIQUE,
                    set_no        INTEGER NOT NULL,
                    pdf_filename  TEXT NOT NULL,
                    generated_at  TIMESTAMPTZ NOT NULL DEFAULT now()
                );
                """
            )
            cur.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_omr_log_school
                    ON omr_generation_log (school_code);
                """
            )
        conn.commit()


def reserve_omr_block(paper_type: str, year: int, count: int):
    """
    Atomically reserves `count` consecutive OMR numbers for paper_type/year
    and returns (start_number, end_number) inclusive, 1-indexed.

    Uses SELECT ... FOR UPDATE to row-lock the counter for the duration of
    the transaction, so concurrent calls (different schools generating at
    the same time) are serialized safely and never collide or skip.
    """
    if count <= 0:
        raise ValueError("count (no_of_students) must be a positive integer")

    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT last_number FROM omr_counters "
                "WHERE paper_type=%s AND year=%s FOR UPDATE",
                (paper_type, year),
            )
            row = cur.fetchone()
            last_number = row[0] if row else 0
            start = last_number + 1
            end = last_number + count

            if row:
                cur.execute(
                    "UPDATE omr_counters SET last_number=%s "
                    "WHERE paper_type=%s AND year=%s",
                    (end, paper_type, year),
                )
            else:
                cur.execute(
                    "INSERT INTO omr_counters (paper_type, year, last_number) "
                    "VALUES (%s,%s,%s)",
                    (paper_type, year, end),
                )
        conn.commit()

    return start, end


def peek_last_omr_number(paper_type: str, year: int) -> int:
    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT last_number FROM omr_counters WHERE paper_type=%s AND year=%s",
                (paper_type, year),
            )
            row = cur.fetchone()
    return row[0] if row else 0


def log_generated_omr(paper_type, school_code, grade, omr_no, set_no, pdf_filename):
    """Records one generated OMR sheet with its generation timestamp."""
    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO omr_generation_log
                    (paper_type, school_code, grade, omr_no, set_no, pdf_filename)
                VALUES (%s,%s,%s,%s,%s,%s)
                RETURNING id, generated_at;
                """,
                (paper_type, school_code, str(grade) if grade is not None else None, omr_no, set_no, pdf_filename),
            )
            result = cur.fetchone()
        conn.commit()
    return {"id": result[0], "generated_at": result[1]}


def get_generation_history(paper_type=None, school_code=None, limit=100):
    """Read-only helper for auditing: list recent generation log rows,
    optionally filtered by paper_type and/or school_code."""
    query = "SELECT paper_type, school_code, grade, omr_no, set_no, pdf_filename, generated_at FROM omr_generation_log"
    conditions = []
    params = []
    if paper_type:
        conditions.append("paper_type=%s")
        params.append(paper_type)
    if school_code:
        conditions.append("school_code=%s")
        params.append(school_code)
    if conditions:
        query += " WHERE " + " AND ".join(conditions)
    query += " ORDER BY generated_at DESC LIMIT %s"
    params.append(limit)

    with _connect() as conn:
        with conn.cursor() as cur:
            cur.execute(query, params)
            rows = cur.fetchall()
    return rows
