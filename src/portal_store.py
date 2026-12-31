"""Local, separate storage for the role portal. No API credentials or dataset edits."""
import hashlib
import hmac
import secrets
import sqlite3
import os
import tempfile
from pathlib import Path
from contextlib import contextmanager
from datetime import datetime, timezone, timedelta
from src.config import BASE_DIR

DB_PATH = BASE_DIR / "data" / "private" / "portal.sqlite3"
ROUNDS = 600_000
ADMIN_USERNAME = "admin"

CLOUD_DB_PATH = Path(tempfile.gettempdir()) / "jne-assist-cloud" / "portal.sqlite3"

def _ensure_schema(con):
    con.execute("""CREATE TABLE IF NOT EXISTS administrators (
        username TEXT PRIMARY KEY, salt BLOB NOT NULL,
        password_hash BLOB NOT NULL, rounds INTEGER NOT NULL
    )""")
    con.execute("""CREATE TABLE IF NOT EXISTS complaints (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        conversation_id TEXT NOT NULL,
        created_at TEXT NOT NULL, category TEXT NOT NULL,
        query TEXT NOT NULL, response TEXT NOT NULL,
        source_ids TEXT NOT NULL, response_time REAL,
        is_example INTEGER NOT NULL DEFAULT 0,
        feedback TEXT NOT NULL DEFAULT ''
    )""")

@contextmanager
def connect():
    cloud = os.getenv("JNE_CLOUD_MODE") == "1"
    if cloud and os.getenv("JNE_STORAGE_MODE") == "postgres":
        from src.cloud_db import connect_postgres
        with connect_postgres() as con:
            _ensure_schema(con)
            yield con
        return
    if cloud and os.getenv("JNE_STORAGE_MODE") != "sqlite_demo":
        raise sqlite3.OperationalError("Mode penyimpanan cloud tidak valid.")
    path = CLOUD_DB_PATH if cloud else DB_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path, timeout=10)
    con.row_factory = sqlite3.Row
    try:
        with con:
            _ensure_schema(con)
            yield con
    finally:
        con.close()

def _hash(password, salt, rounds=ROUNDS):
    return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, rounds)

def valid_password(password):
    return 10 <= len(password) <= 128

def admin_exists():
    with connect() as con:
        return con.execute("SELECT 1 FROM administrators WHERE username=?", (ADMIN_USERNAME,)).fetchone() is not None

def initialize_admin(password):
    if not valid_password(password):
        raise ValueError("Password harus 10–128 karakter.")
    salt = secrets.token_bytes(32)
    with connect() as con:
        result = con.execute(
            "INSERT OR IGNORE INTO administrators VALUES (?, ?, ?, ?)",
            (ADMIN_USERNAME, salt, _hash(password, salt), ROUNDS),
        )
        return result.rowcount == 1

def verify_admin(username, password):
    if len(password) > 128 or username != ADMIN_USERNAME:
        return False
    with connect() as con:
        row = con.execute("SELECT * FROM administrators WHERE username=?", (username,)).fetchone()
    return bool(row and hmac.compare_digest(
        row["password_hash"], _hash(password, row["salt"], row["rounds"])
    ))

def change_password(current, new):
    if not valid_password(new):
        raise ValueError("Password harus 10–128 karakter.")
    if not verify_admin(ADMIN_USERNAME, current):
        return False
    salt = secrets.token_bytes(32)
    with connect() as con:
        con.execute("UPDATE administrators SET salt=?, password_hash=?, rounds=? WHERE username=?",
                    (salt, _hash(new, salt), ROUNDS, ADMIN_USERNAME))
    return True

def save_complaint(conversation_id, query, answer, response, is_example=False, save_text=False):
    """Avoid storing complaint text/response by default; explicit synthetic-data opt-in."""
    timestamp = datetime.now(timezone(timedelta(hours=8))).isoformat(timespec="seconds")
    with connect() as con:
        cur = con.execute("""INSERT INTO complaints
            (conversation_id, created_at, category, query, response, source_ids, response_time, is_example)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (conversation_id, timestamp, answer.get("category", ""),
             query if save_text or is_example else "",
             response if save_text or is_example else "",
             "|".join(answer.get("source_ids", [])), answer.get("response_time"), int(is_example)))
        return cur.lastrowid

def save_feedback(record_id, conversation_id, label):
    if label not in {"Membantu", "Perlu perbaikan"}:
        raise ValueError("Feedback tidak dikenal.")
    with connect() as con:
        con.execute("UPDATE complaints SET feedback=? WHERE id=? AND conversation_id=?",
                    (label, record_id, conversation_id))

def list_complaints():
    with connect() as con:
        return [dict(row) for row in con.execute(
            "SELECT id, created_at, category, query, response, source_ids, response_time, is_example, feedback FROM complaints ORDER BY id DESC")]
