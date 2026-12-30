"""Additive ticket workflow using the existing local SQLite database."""
import hashlib
import hmac
import re
import secrets
from datetime import datetime, timezone, timedelta
from contextlib import contextmanager
from src import portal_store
from src.config import COMPLAINT_CATEGORIES

WAIT = "Menunggu CS"
WORK = "Dalam penanganan"
INFO = "Menunggu informasi"
DONE = "Selesai"
STATUSES = (WAIT, WORK, INFO, DONE)
RESI = re.compile(r"SIM-\d{6}", re.ASCII)
PERSONAL = re.compile(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}|\d(?:[\d .-]*\d){7,}")

def _now():
    return datetime.now(timezone(timedelta(hours=8))).isoformat(timespec="seconds")

def _valid_text(text, limit):
    return bool(text.strip()) and len(text) <= limit and not PERSONAL.search(text)

@contextmanager
def connect():
    with portal_store.connect() as con:
        con.execute("""CREATE TABLE IF NOT EXISTS complaint_tickets (
            id INTEGER PRIMARY KEY AUTOINCREMENT, origin_key TEXT NOT NULL UNIQUE,
            access_hash TEXT NOT NULL, resi TEXT NOT NULL, category TEXT NOT NULL,
            complaint TEXT NOT NULL, details TEXT NOT NULL, initial_response TEXT NOT NULL,
            source_ids TEXT NOT NULL, status TEXT NOT NULL, created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL, draft TEXT NOT NULL DEFAULT '',
            draft_sources TEXT NOT NULL DEFAULT ''
        )""")
        con.execute("""CREATE TABLE IF NOT EXISTS ticket_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT, ticket_id INTEGER NOT NULL,
            sender TEXT NOT NULL, message TEXT NOT NULL, created_at TEXT NOT NULL,
            status TEXT NOT NULL, FOREIGN KEY(ticket_id) REFERENCES complaint_tickets(id)
        )""")
        yield con

def ticket_number(ticket_id):
    return f"CMP-{int(ticket_id):06d}"

def _public(row):
    if row is None:
        return None
    result = dict(row)
    result.pop("access_hash", None)
    result.pop("origin_key", None)
    result["number"] = ticket_number(result["id"])
    return result

def create_ticket(origin_key, resi, category, complaint, details, response, sources):
    resi = resi.strip().upper()
    if not RESI.fullmatch(resi):
        raise ValueError("Gunakan nomor referensi SIM- diikuti enam angka (misalnya SIM-000001).")
    if category not in COMPLAINT_CATEGORIES:
        raise ValueError("Kategori harus teridentifikasi dahulu.")
    if not _valid_text(complaint, 3000) or not _valid_text(details, 600):
        raise ValueError("Lengkapi detail keluhan tanpa data pribadi (maksimal 600 karakter).")
    token = secrets.token_urlsafe(18)
    digest = hashlib.sha256(token.encode()).hexdigest()
    now = _now()
    with connect() as con:
        cur = con.execute("""INSERT OR IGNORE INTO complaint_tickets
            (origin_key, access_hash, resi, category, complaint, details, initial_response,
             source_ids, status, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (origin_key, digest, resi, category, complaint.strip(), details.strip(), response,
             "|".join(sources), WAIT, now, now))
        if cur.rowcount != 1:
            raise ValueError("Tiket untuk respons ini sudah dibuat. Gunakan nomor dan kode yang disimpan.")
        return ticket_number(cur.lastrowid), token

def _authorized(con, number, code):
    if not re.fullmatch(r"CMP-\d{6,12}", number.strip().upper()) or not 1 <= len(code) <= 64:
        return None
    ticket_id = int(number.strip().upper()[4:])
    row = con.execute("SELECT * FROM complaint_tickets WHERE id=?", (ticket_id,)).fetchone()
    if row is None or not hmac.compare_digest(row["access_hash"], hashlib.sha256(code.strip().encode()).hexdigest()):
        return None
    return row

def _events(con, ticket_id):
    return [dict(row) for row in con.execute(
        "SELECT sender, message, created_at, status FROM ticket_events WHERE ticket_id=? ORDER BY id", (ticket_id,))]

def get_customer_ticket(number, code):
    with connect() as con:
        row = _authorized(con, number, code)
        if row is None:
            return None
        ticket = _public(row)
        # Unpublished drafts and internal source references are never exposed to guests.
        for field in ("draft", "draft_sources", "source_ids"):
            ticket.pop(field, None)
        ticket["events"] = _events(con, row["id"])
        return ticket

def list_tickets():
    with connect() as con:
        return [_public(row) for row in con.execute("SELECT * FROM complaint_tickets ORDER BY id DESC")]

def get_admin_ticket(ticket_id):
    with connect() as con:
        ticket = _public(con.execute("SELECT * FROM complaint_tickets WHERE id=?", (ticket_id,)).fetchone())
        if ticket:
            ticket["events"] = _events(con, ticket_id)
        return ticket

def save_draft(ticket_id, message, sources):
    if not _valid_text(message, 3000):
        raise ValueError("Draf harus terisi dan bebas data pribadi.")
    with connect() as con:
        cur = con.execute("UPDATE complaint_tickets SET draft=?, draft_sources=?, updated_at=? WHERE id=? AND status<>?",
                          (message.strip(), "|".join(sources), _now(), ticket_id, DONE))
        if cur.rowcount != 1:
            raise ValueError("Tiket tidak tersedia atau sudah selesai.")

def publish_reply(ticket_id, message, status):
    if status not in (WORK, INFO, DONE) or not _valid_text(message, 3000):
        raise ValueError("Isi respons yang valid dan pilih status tindak lanjut.")
    with connect() as con:
        now = _now()
        cur = con.execute("UPDATE complaint_tickets SET status=?, updated_at=?, draft='', draft_sources='' WHERE id=? AND status<>?",
                          (status, now, ticket_id, DONE))
        if cur.rowcount != 1:
            raise ValueError("Tiket tidak tersedia atau sudah selesai.")
        con.execute("INSERT INTO ticket_events (ticket_id,sender,message,created_at,status) VALUES (?,?,?,?,?)",
                    (ticket_id, "Customer Service", message.strip(), now, status))

def customer_followup(number, code, message):
    if not _valid_text(message, 600):
        raise ValueError("Isi informasi tambahan tanpa data pribadi (maksimal 600 karakter).")
    with connect() as con:
        row = _authorized(con, number, code)
        if row is None:
            raise ValueError("Nomor tiket atau kode akses tidak sesuai.")
        now = _now()
        cur = con.execute("UPDATE complaint_tickets SET status=?, updated_at=? WHERE id=? AND status<>?",
                          (WAIT, now, row["id"], DONE))
        if cur.rowcount != 1:
            raise ValueError("Tiket sudah selesai.")
        con.execute("INSERT INTO ticket_events (ticket_id,sender,message,created_at,status) VALUES (?,?,?,?,?)",
                    (row["id"], "Pelanggan", message.strip(), now, WAIT))
