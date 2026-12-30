"""Cloud-only startup; secrets are supplied by the deployment owner."""
import os
import hashlib
import threading
from functools import lru_cache
from pathlib import Path

_INDEX_LOCK = threading.Lock()

def configure(secrets):
    # Root-level Streamlit secrets are used explicitly; no .env is copied.
    key = str(secrets.get("GOOGLE_API_KEY", "")).strip()
    password = str(secrets.get("JNE_ADMIN_PASSWORD", ""))
    mode = str(secrets.get("JNE_STORAGE_MODE", "postgres")).strip()
    database_url = str(secrets.get("JNE_DATABASE_URL", "")).strip()
    model = str(secrets.get("GEMINI_MODEL", "gemini-3.5-flash-lite")).strip()
    if not key or len(password) < 16 or len(password) > 128 or not password.strip():
        raise ValueError("Missing cloud credentials.")
    if mode not in ("postgres", "sqlite_demo"):
        raise ValueError("Invalid storage mode.")
    if mode == "postgres" and not database_url.startswith(("postgresql://", "postgres://")):
        raise ValueError("Persistent database URL required.")
    if model not in ("gemini-3.5-flash-lite", "models/gemini-3.5-flash-lite"):
        raise ValueError("Use the evaluated model.")
    os.environ.update(JNE_CLOUD_MODE="1", JNE_STORAGE_MODE=mode,
                      JNE_DATABASE_URL=database_url, GOOGLE_API_KEY=key,
                      GEMINI_MODEL=model, JNE_ADMIN_PASSWORD=password)
    # Avoid the Xet download path that failed in the original local setup.
    os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
    os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")
    os.environ.setdefault("OMP_NUM_THREADS", "2")
    os.environ.setdefault("MKL_NUM_THREADS", "2")

def is_cloud():
    return os.environ.get("JNE_CLOUD_MODE") == "1"

@lru_cache(maxsize=1)
def initialize_cloud():
    if not is_cloud():
        raise RuntimeError("Cloud mode was not configured.")
    from src import portal_store
    # INSERT with conflict protection makes simultaneous first sessions safe.
    # Never replace an existing administrator or use a public setup form.
    if not portal_store.admin_exists():
        portal_store.initialize_admin(os.environ["JNE_ADMIN_PASSWORD"])
    if not portal_store.admin_exists():
        raise RuntimeError("Admin not initialized.")

@lru_cache(maxsize=1)
def ensure_index():
    """Read the committed KB without rewriting any dataset; index only at first AI use."""
    if not is_cloud():
        return
    with _INDEX_LOCK:
        from src.config import PROCESSED_DATA_PATH, VECTOR_STORE_DIR, EMBEDDING_MODEL
        from src.preprocessing import load_csv, validate_and_clean, EXPECTED_TYPE_COUNTS
        from src.vector_db import get_collection, build_index
        from collections import Counter
        columns, rows = load_csv(PROCESSED_DATA_PATH)
        rows = validate_and_clean(rows, columns)
        if len(rows) != 51 or Counter(r["document_type"] for r in rows) != EXPECTED_TYPE_COUNTS:
            raise RuntimeError("Knowledge base is incomplete.")
        if Counter(r["category_id"] for r in rows) != {"C01":17,"C02":17,"C03":17}:
            raise RuntimeError("Knowledge base category counts differ.")
        digest = hashlib.sha256(PROCESSED_DATA_PATH.read_bytes() + EMBEDDING_MODEL.encode()).hexdigest()
        marker = VECTOR_STORE_DIR / ".kb_sha256"
        collection = get_collection()
        expected_ids = {r["id"] for r in rows}
        if marker.is_file() and marker.read_text(encoding="ascii") == digest and set(collection.get(include=[])["ids"]) == expected_ids:
            return
        build_index(rows=rows)
        marker.write_text(digest, encoding="ascii")
