"""PostgreSQL access layer (psycopg 3). All queries are parameterised."""
from contextlib import contextmanager
import psycopg
from psycopg.rows import dict_row
from .config import db_params

_conn = None


def connect(dbname=None, autocommit=True):
    p = db_params()
    if dbname:
        p["dbname"] = dbname
    return psycopg.connect(**p, autocommit=autocommit, row_factory=dict_row, connect_timeout=5)


def get_conn():
    global _conn
    if _conn is None or _conn.closed:
        _conn = connect()
    return _conn


def close():
    global _conn
    if _conn is not None and not _conn.closed:
        try:
            _conn.close()
        except Exception:
            pass
    _conn = None


def _run(fn):
    try:
        return fn()
    except psycopg.OperationalError:
        close()          # stale connection -> reconnect once
        return fn()


def query(sql, params=None):
    def go():
        with get_conn().cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchall() if cur.description else []
    return _run(go)


def query_one(sql, params=None):
    rows = query(sql, params)
    return rows[0] if rows else None


def scalar(sql, params=None, default=None):
    row = query_one(sql, params)
    if not row:
        return default
    v = list(row.values())[0]
    return default if v is None else v


def execute(sql, params=None):
    """Run a write statement. Returns fetched rows when the statement has RETURNING."""
    return query(sql, params)


@contextmanager
def transaction():
    """with db.transaction() as cur: cur.execute(...)  (commits or rolls back as a unit)"""
    conn = get_conn()
    with conn.transaction():
        with conn.cursor() as cur:
            yield cur


class Where:
    """Small helper to build safe dynamic WHERE clauses."""

    def __init__(self):
        self.parts, self.params = [], []

    def add(self, cond, *params):
        self.parts.append(cond)
        self.params.extend(params)
        return self

    def sql(self):
        return ("WHERE " + " AND ".join(self.parts)) if self.parts else ""


def like(text):
    return "%" + text.strip() + "%"
