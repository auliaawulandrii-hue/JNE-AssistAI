"""Uji pipeline tanpa memanggil Gemini atau mengubah indeks."""
import pytest
from src import rag_pipeline as rag


def test_response_with_verified_sources(monkeypatch):
    monkeypatch.setattr(rag, "search_category_evidence", lambda q: [{"id": "CASE-021"}])
    docs = [
        {"id": "RESP-011", "document_type": "response_template"},
        {"id": "DEF-003", "document_type": "definition"},
    ]
    monkeypatch.setattr(rag, "retrieve_category_context", lambda q, c: docs)
    answers = iter([
        {"category": "C03", "intent": "response"},
        {"explanation": "Barang rusak.", "information_needed": ["Kondisi barang"],
         "first_response": "Mohon maaf atas kerusakan barang.",
         "source_ids": ["RESP-011", "DEF-003"]},
    ])
    monkeypatch.setattr(rag, "generate_json", lambda *a: next(answers))
    result = rag.ask("Barang sampai pecah.")
    assert result["category"] == "C03"
    assert result["source_ids"] == ["RESP-011", "DEF-003"]
    assert result["first_response"]
    assert result["response_time"] >= 0


@pytest.mark.parametrize("category", ["OOD", "CLARIFY"])
def test_no_draft_when_outside_scope(monkeypatch, category):
    monkeypatch.setattr(rag, "search_category_evidence", lambda q: [])
    monkeypatch.setattr(rag, "generate_json", lambda *a: {
        "category": category, "intent": "response", "message": "Mohon klarifikasi."})
    def no_context(*args):
        pytest.fail("Tidak boleh mengambil template.")
    monkeypatch.setattr(rag, "retrieve_category_context", no_context)
    result = rag.ask("Pertanyaan")
    assert result["category"] == category
    assert not result["first_response"] and not result["source_ids"]


def test_unknown_source_rejected(monkeypatch):
    monkeypatch.setattr(rag, "search_category_evidence", lambda q: [])
    monkeypatch.setattr(rag, "retrieve_category_context", lambda *a: [
        {"id": "RESP-001", "document_type": "response_template"}])
    answers = iter([
        {"category": "C01", "intent": "response"},
        {"explanation": "Terlambat.", "information_needed": [], "first_response": "Maaf.",
         "source_ids": ["RESP-999"]},
    ])
    monkeypatch.setattr(rag, "generate_json", lambda *a: next(answers))
    with pytest.raises(RuntimeError, match="Sumber"):
        rag.ask("Paket terlambat.")


def test_privacy_and_empty_input():
    assert rag.ask("")["category"] == "CLARIFY"
    assert rag.ask("Resi 123456789012")["category"] == "CLARIFY"
    assert rag.ask("email pengguna@example.com")["category"] == "CLARIFY"



def test_official_template_claim_rejected(monkeypatch):
    monkeypatch.setattr(rag, "search_category_evidence", lambda q: [])
    monkeypatch.setattr(rag, "retrieve_category_context", lambda *a: [
        {"id": "RESP-001", "document_type": "response_template"}])
    answers = iter([
        {"category": "C01", "intent": "response"},
        {"explanation": "Menggunakan templat resmi.", "information_needed": [],
         "first_response": "Mohon maaf.", "source_ids": ["RESP-001"]},
    ])
    monkeypatch.setattr(rag, "generate_json", lambda *a: next(answers))
    with pytest.raises(RuntimeError, match="referensi resmi"):
        rag.ask("Paket terlambat.")
