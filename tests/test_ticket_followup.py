from unittest.mock import patch
import pytest
from src import ticket_followup as f, ticket_store as store

@pytest.mark.parametrize("category,latest,expected", [
    ("C01", "baik, kurir sudah menghubungi untuk pengantaran ulang paket", store.WORK),
    ("C01", "Paket sudah diterima.", store.DONE),
    ("C02", "Paket sudah saya terima.", store.DONE),
    ("C02", "Status menunjukkan paket sudah diterima.", store.WORK),
    ("C01", "Paket sudah diterima?", store.WORK),
    ("C01", "Paket sudah sampai di gudang.", store.WORK),
    ("C01", "Paket belum diterima.", store.WORK),
    ("C01", "Jika paket sudah diterima, saya kabari.", store.WORK),
    ("C01", "Paket sudah diterima tapi rusak.", store.WORK),
    ("C03", "Paket sudah diterima.", store.WORK),
    ("C03", "Masalah kerusakan sudah selesai.", store.DONE),
    ("C03", "Kerusakan sudah ditangani.", store.WORK),
])
def test_closure_gate(category, latest, expected):
    ticket = dict(category=category, status=store.WAIT, complaint="Keluhan awal",
                  details="Detail", initial_response="Mohon maaf.", resi="SIM-123456",
                  events=[dict(sender="Customer Service", message="Kami bantu tindak lanjut."),
                          dict(sender="Pelanggan", message=latest)])
    docs = [dict(id="RESP-001", document_type="response_template", content="Template")]
    result = dict(explanation="Analisis.", information_needed=[], followup_response="Tiket selesai.",
                  source_ids=["RESP-001"], recommended_status="DONE", status_reason="Selesai.",
                  resolution_evidence=latest)
    with patch.object(f, "retrieve_category_context", return_value=docs) as retrieval, \
         patch.object(f, "generate_json", return_value=result) as gen:
        answer = f.analyze_followup(ticket)
        assert answer["recommended_status"] == expected
        if expected == store.WORK:
            assert answer["followup_response"] != result["followup_response"]
        else:
            assert "AI merekomendasikan status Selesai" in answer["explanation"]
            assert "setelah petugas memilih status dan mengirim respons" in answer["explanation"]
        payload = gen.call_args.args[1]
        assert payload["history"][0]["sender"] == "Customer Service"
        assert payload["history"][-1]["message"] == latest
        assert "SIM-123456" not in str(payload)
        assert retrieval.call_args.args[1] == category

def test_staff_statement_not_customer_confirmation_and_invalid_sources():
    ticket = dict(category="C01", status=store.WORK, complaint="Paket SIM-123456 belum sampai",
                  details="Detail 081234567890", initial_response="Mohon maaf.",
                  events=[dict(sender="Customer Service", message="Paket sudah diterima.")])
    docs = [dict(id="RESP-001", document_type="response_template", content="Template")]
    result = dict(explanation="Analisis.", information_needed=[], followup_response="Tiket selesai.",
                  source_ids=["RESP-001"], recommended_status="DONE", status_reason="Selesai.",
                  resolution_evidence="Paket sudah diterima.")
    with patch.object(f, "retrieve_category_context", return_value=docs), \
         patch.object(f, "generate_json", return_value=result) as gen:
        assert f.analyze_followup(ticket)["recommended_status"] == store.WORK
        assert "081234567890" not in str(gen.call_args.args[1])
        assert "SIM-123456" not in str(gen.call_args.args[1])
        result["source_ids"] = ["FAKE"]
        with pytest.raises(RuntimeError, match="Sumber jawaban"):
            f.analyze_followup(ticket)

def test_work_or_info_can_remain_model_generated():
    ticket = dict(category="C03", status=store.WAIT, complaint="Barang retak",
                  details="Kemasan penyok", initial_response="Mohon maaf.",
                  events=[dict(sender="Pelanggan", message="Bagian tutup retak.")])
    docs = [dict(id="RESP-015", document_type="response_template", content="Template")]
    result = dict(explanation="Butuh detail.", information_needed=["Kondisi isi"],
                  followup_response="Mohon informasikan kondisi isi barang.",
                  source_ids=["RESP-015"], recommended_status="INFO",
                  status_reason="Informasi kondisi isi belum tersedia.", resolution_evidence="")
    with patch.object(f, "retrieve_category_context", return_value=docs), \
         patch.object(f, "generate_json", return_value=result):
        answer = f.analyze_followup(ticket)
        assert answer["recommended_status"] == store.INFO
        assert answer["followup_response"] == result["followup_response"]
