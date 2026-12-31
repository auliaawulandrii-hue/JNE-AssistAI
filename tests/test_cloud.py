"""Isolated deployment checks; never access the laptop database or real API."""
import pytest
from src import cloud_runtime, portal_store, ticket_store
from src.cloud_db import translate, Cursor

@pytest.fixture
def cloud(monkeypatch, tmp_path):
    for key in ("JNE_CLOUD_MODE", "JNE_STORAGE_MODE", "JNE_DATABASE_URL",
                "GOOGLE_API_KEY", "GEMINI_MODEL", "JNE_ADMIN_PASSWORD"):
        monkeypatch.setenv(key, "")
    monkeypatch.setattr(portal_store, "CLOUD_DB_PATH", tmp_path / "cloud.sqlite3")
    monkeypatch.setattr(portal_store, "DB_PATH", tmp_path / "local.sqlite3")
    cloud_runtime.initialize_cloud.cache_clear()
    yield
    cloud_runtime.initialize_cloud.cache_clear()

def fake_secrets():
    return dict(GOOGLE_API_KEY="test-only-not-a-key", JNE_ADMIN_PASSWORD="test-only-password-long",
                JNE_STORAGE_MODE="sqlite_demo")

def test_secrets_required(cloud):
    with pytest.raises(ValueError):
        cloud_runtime.configure({})
    settings = fake_secrets()
    settings["JNE_STORAGE_MODE"] = "postgres"
    with pytest.raises(ValueError):
        cloud_runtime.configure(settings)

def test_admin_bootstrap(cloud):
    cloud_runtime.configure(fake_secrets())
    cloud_runtime.initialize_cloud()
    assert portal_store.verify_admin("admin", "test-only-password-long")
    assert not portal_store.verify_admin("admin", "wrong")
    cloud_runtime.initialize_cloud.cache_clear()
    settings = fake_secrets()
    settings["JNE_ADMIN_PASSWORD"] = "different-test-password"
    cloud_runtime.configure(settings)
    cloud_runtime.initialize_cloud()
    assert portal_store.verify_admin("admin", "test-only-password-long")
    assert not portal_store.DB_PATH.exists()

def test_ticket_workflow_cloud_sqlite(cloud):
    cloud_runtime.configure(fake_secrets())
    number, code = ticket_store.create_ticket("test-origin", "SIM-000001", "C01",
        "Paket belum sampai", "Paket terlambat", "Mohon maaf", ["C01"])
    assert ticket_store.get_customer_ticket(number, "wrong") is None
    ticket = ticket_store.get_customer_ticket(number, code)
    assert ticket["status"] == ticket_store.WAIT
    ticket_store.save_draft(ticket["id"], "Mohon tunggu pemeriksaan", ["C01"])
    assert "draft" not in ticket_store.get_customer_ticket(number, code)
    ticket_store.publish_reply(ticket["id"], "Mohon informasi tambahan", ticket_store.INFO)
    ticket_store.customer_followup(number, code, "Paket masih belum tiba")
    ticket_store.publish_reply(ticket["id"], "Penanganan selesai", ticket_store.DONE)
    assert ticket_store.get_customer_ticket(number, code)["status"] == ticket_store.DONE
    assert len(ticket_store.get_customer_ticket(number, code)["events"]) == 3
    assert not portal_store.DB_PATH.exists()

def test_postgres_sql_translation():
    statement, generated = translate("INSERT OR IGNORE INTO complaint_tickets (origin_key) VALUES (?)")
    assert statement == "INSERT INTO complaint_tickets (origin_key) VALUES (%s) ON CONFLICT DO NOTHING RETURNING id"
    assert generated
    statement, generated = translate("CREATE TABLE t (id INTEGER PRIMARY KEY AUTOINCREMENT, salt BLOB NOT NULL, response_time REAL)")
    assert "BIGSERIAL PRIMARY KEY" in statement
    assert "BYTEA" in statement and "DOUBLE PRECISION" in statement
    assert not generated

def test_returning_id():
    class Raw:
        rowcount = 1
        def fetchone(self):
            return {"id": 12}
    assert Cursor(Raw(), True).lastrowid == 12

def test_cloud_index_build_and_reuse(cloud, monkeypatch, tmp_path):
    from src import config, vector_db
    from src.preprocessing import load_csv
    settings = fake_secrets()
    cloud_runtime.configure(settings)
    path = tmp_path / "vector"
    path.mkdir()
    monkeypatch.setattr(config, "VECTOR_STORE_DIR", path)
    _, rows = load_csv(config.PROCESSED_DATA_PATH)
    original = config.PROCESSED_DATA_PATH.read_bytes()
    calls = []
    class Collection:
        ids = []
        def get(self, include):
            return {"ids": self.ids}
    collection = Collection()
    def build(rows):
        calls.append(len(rows))
        collection.ids = [row["id"] for row in rows]
    monkeypatch.setattr(vector_db, "get_collection", lambda: collection)
    monkeypatch.setattr(vector_db, "build_index", build)
    cloud_runtime.ensure_index.cache_clear()
    try:
        cloud_runtime.ensure_index()
        cloud_runtime.ensure_index.cache_clear()
        cloud_runtime.ensure_index()
        assert calls == [51]
        assert len(rows) == 51 and config.PROCESSED_DATA_PATH.read_bytes() == original
    finally:
        cloud_runtime.ensure_index.cache_clear()

@pytest.mark.parametrize("field,value,code", [
    ("GOOGLE_API_KEY", "", "CFG_API_KEY"),
    ("GOOGLE_API_KEY", "MASUKKAN_API_KEY_GEMINI_LAMA", "CFG_API_KEY"),
    ("JNE_ADMIN_PASSWORD", "short", "CFG_ADMIN_PASSWORD"),
    ("JNE_ADMIN_PASSWORD", "BUAT_PASSWORD_ADMIN_BARU", "CFG_ADMIN_PASSWORD"),
    ("JNE_STORAGE_MODE", "wrong", "CFG_STORAGE_MODE"),
    ("GEMINI_MODEL", "wrong", "CFG_GEMINI_MODEL"),
])
def test_safe_config_diagnostic(cloud, field, value, code):
    settings = fake_secrets()
    settings[field] = value
    with pytest.raises(cloud_runtime.CloudConfigError) as error:
        cloud_runtime.configure(settings)
    assert error.value.code == code
    assert str(error.value) == code

def test_database_url_diagnostic(cloud):
    settings = fake_secrets()
    settings["JNE_STORAGE_MODE"] = "postgres"
    settings["JNE_DATABASE_URL"] = "psql 'postgresql://test-only:secret@host/db'"
    with pytest.raises(cloud_runtime.CloudConfigError) as error:
        cloud_runtime.configure(settings)
    assert str(error.value) == "CFG_DATABASE_URL"
