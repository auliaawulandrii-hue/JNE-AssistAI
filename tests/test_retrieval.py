"""Smoke test semantik; bukan dataset final evaluasi."""
from src.vector_db import get_collection
from src.retriever import search_category_evidence


def test_index_count():
    assert get_collection().count() == 51


def test_search_returns_category_evidence():
    matches = search_category_evidence("Paket saya tiba dalam kondisi pecah.", 3)
    assert matches and len(matches) <= 3
    assert all(m["id"].startswith(("DEF-", "CASE-")) for m in matches)
    assert all(m["category_id"] in {"C01", "C02", "C03"} for m in matches)
