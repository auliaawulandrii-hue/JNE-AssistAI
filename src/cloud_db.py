"""PostgreSQL adapter for the existing parameterized SQLite store statements."""
import os
import sqlite3
from contextlib import contextmanager

class CloudStorageError(sqlite3.OperationalError):
    def __init__(self, code):
        self.code = code
        super().__init__(code)

class Cursor:
    def __init__(self, raw, generated=False):
        self.raw = raw
        self.rowcount = raw.rowcount
        self.lastrowid = None
        if generated and self.rowcount > 0:
            row = raw.fetchone()
            self.lastrowid = row["id"] if row else None

    def fetchone(self):
        return self.raw.fetchone()

    def __iter__(self):
        return iter(self.raw)

def translate(sql):
    # SQL is static code in portal_store / ticket_store; parameters stay separate.
    sql = sql.replace("INTEGER PRIMARY KEY AUTOINCREMENT", "BIGSERIAL PRIMARY KEY")
    sql = sql.replace(" BLOB ", " BYTEA ").replace(" REAL", " DOUBLE PRECISION")
    sql = sql.replace("ticket_id INTEGER", "ticket_id BIGINT")
    sql = sql.replace("?", "%s").strip().rstrip(";")
    ignore = sql.startswith("INSERT OR IGNORE INTO ")
    if ignore:
        sql = sql.replace("INSERT OR IGNORE INTO ", "INSERT INTO ", 1)
        sql += " ON CONFLICT DO NOTHING"
    generated = sql.startswith(("INSERT INTO complaints", "INSERT INTO complaint_tickets"))
    if generated:
        sql += " RETURNING id"
    return sql, generated

class Connection:
    def __init__(self, raw):
        self.raw = raw

    def execute(self, sql, params=()):
        statement, generated = translate(sql)
        return Cursor(self.raw.execute(statement, params), generated)

@contextmanager
def connect_postgres():
    # Lazy import preserves the existing SQLite-only local installation.
    try:
        import psycopg
        from psycopg.rows import dict_row
    except ImportError:
        raise CloudStorageError("DB_DRIVER") from None
    try:
        with psycopg.connect(os.environ["JNE_DATABASE_URL"], row_factory=dict_row,
                             sslmode="require", connect_timeout=10) as raw:
            # Serialize the tiny schema-init/transaction workflow across sessions.
            raw.execute("SELECT pg_advisory_xact_lock(173839214)")
            yield Connection(raw)
    except psycopg.Error as exc:
        # Only fixed diagnostic codes; never print the original DSN, SQL or error.
        state = getattr(exc, "sqlstate", None)
        if state and state.startswith("28"):
            code = "DB_AUTH"
        elif state == "3D000":
            code = "DB_NAME"
        elif state == "42501":
            code = "DB_PERMISSION"
        elif state and state.startswith("42"):
            code = "DB_SCHEMA"
        elif isinstance(exc, psycopg.OperationalError):
            code = "DB_CONNECTION"
        else:
            code = "DB_OTHER"
        print(f"[JNE CLOUD] PostgreSQL diagnostic: {code}", flush=True)
        raise CloudStorageError(code) from None
