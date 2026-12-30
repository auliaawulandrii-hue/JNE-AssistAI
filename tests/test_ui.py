"""Stage 7 UI regression tests (no Gemini usage in mocked tests)."""
from unittest.mock import patch
import pytest
from src import portal_store
from streamlit.testing.v1 import AppTest
from src.config import BASE_DIR

TEST_PASSWORD = "unit-test-passphrase"
@pytest.fixture(autouse=True)
def isolated_database(tmp_path, monkeypatch):
    monkeypatch.setattr(portal_store, "DB_PATH", tmp_path / "portal.sqlite3")

def click_label(at, label):
    return next(w for w in at.button if w.label == label).click().run()

def landing():
    return AppTest.from_file(str(BASE_DIR / "app.py"), default_timeout=120).run()

def app():
    portal_store.initialize_admin(TEST_PASSWORD)
    at = landing()
    at.button(key="enter_admin").click().run()
    at.text_input(key="login_password").set_value(TEST_PASSWORD)
    click_label(at, "Masuk")
    assert at.session_state["role"] == "admin"
    at.radio(key="page").set_value("AI Assistant").run()
    return at

def assert_ok(at):
    assert not at.exception, list(at.exception)

def test_pages_and_filters():
    at = app()
    assert_ok(at)
    at.radio(key="page").set_value("Knowledge Base").run()
    assert_ok(at)
    assert len(at.dataframe[0].value) == 51
    at.selectbox(key="kb_category").set_value("C02 – Delivered Belum Diterima").run()
    assert_ok(at)
    assert len(at.dataframe[0].value) == 17
    at.selectbox(key="kb_kind").set_value("Template respons").run()
    assert_ok(at)
    assert len(at.dataframe[0].value) == 5
    at.text_input(key="kb_search").set_value("zzzzzzzzzz").run()
    assert_ok(at)
    assert len(at.dataframe[0].value) == 0
    at.radio(key="page").set_value("Model Evaluation").run()
    assert_ok(at)
    assert at.metric[0].value == "25"
    at.radio(key="page").set_value("About Project").run()
    assert_ok(at)

def test_chat_and_feedback():
    answer = dict(category="C01", explanation="Paket terlambat.",
                  information_needed=["Estimasi pengiriman"],
                  first_response="Mohon maaf atas keterlambatan.",
                  sources=[dict(id="RESP-001", document_type="response_template",
                                content="Mohon maaf atas keterlambatan.")],
                  response_time=1.0)
    at = app()
    with patch("src.rag_pipeline.ask", return_value=answer) as ask:
        at.button(key="quick_0").click().run()
        assert_ok(at)
        assert ask.call_count == 1
        assert len(at.session_state["messages"]) == 1
        assert at.code[0].value == answer["first_response"]
        at.button(key="good_0").click().run()
        assert_ok(at)
        assert at.session_state["feedback"][0] == "Membantu"
        at.chat_input[0].set_value("Ada komplain keterlambatan.").run()
        assert_ok(at)
        assert ask.call_count == 2
        at.chat_input[0].set_value("tes@example.com").run()
        assert_ok(at)
        assert ask.call_count == 2
        assert len(at.session_state["messages"]) == 2
        assert at.warning
        at.button(key="new_chat").click().run()
        assert_ok(at)
        assert not at.session_state["messages"]
        assert not at.session_state["feedback"]

def test_error_is_safe():
    at = app()
    with patch("src.rag_pipeline.ask", side_effect=RuntimeError("private diagnostic")):
        at.button(key="quick_1").click().run()
        assert_ok(at)
        assert at.warning
        assert "private diagnostic" not in at.warning[0].value
        assert not at.session_state["messages"]

def test_guest_customer_and_private_history():
    at = landing()
    assert_ok(at)
    assert at.session_state["role"] == "home"
    at.button(key="enter_customer").click().run()
    assert_ok(at)
    assert at.session_state["role"] == "customer"
    assert not at.radio
    assert not at.text_input
    answer = dict(category="C01", first_response="Mohon maaf atas keterlambatan.",
                  explanation="Analisis internal", information_needed=[],
                  sources=[], source_ids=["RESP-001"], response_time=1.2)
    with patch("src.rag_pipeline.ask", return_value=answer) as ask:
        at.button(key="customer_quick_0").click().run()
        assert_ok(at)
        assert ask.call_count == 1
        assert len(at.session_state["messages"]) == 1
        assert not at.code
        assert not at.expander
        assert portal_store.list_complaints()[0]["query"]
        at.button(key="customer_good_0").click().run()
        assert portal_store.list_complaints()[0]["feedback"] == "Membantu"
        at.chat_input[0].set_value("Kiriman belum datang setelah estimasi.").run()
        assert_ok(at)
        assert portal_store.list_complaints()[0]["query"] == ""
        at.checkbox(key="customer_save_text").set_value(True).run()
        at.chat_input[0].set_value("Paket belum tiba setelah jadwal.").run()
        assert_ok(at)
        assert portal_store.list_complaints()[0]["query"] == "Paket belum tiba setelah jadwal."
        at.chat_input[0].set_value("email uji@example.com").run()
        assert_ok(at)
        assert ask.call_count == 3
        assert len(portal_store.list_complaints()) == 3
        at.button(key="customer_new_chat").click().run()
        assert not at.session_state["messages"]
        at.button(key="customer_exit").click().run()
        assert at.session_state["role"] == "home"
        assert not at.session_state["messages"]

def test_admin_first_setup_wrong_password_logout():
    at = landing()
    at.button(key="enter_admin").click().run()
    assert_ok(at)
    assert at.session_state["role"] == "admin_login"
    assert not at.radio
    at.text_input(key="setup_password").set_value(TEST_PASSWORD)
    at.text_input(key="setup_confirm").set_value(TEST_PASSWORD)
    click_label(at, "Simpan password dan masuk")
    assert_ok(at)
    assert at.session_state["role"] == "admin"
    assert portal_store.verify_admin("admin", TEST_PASSWORD)
    at.radio(key="page").set_value("Riwayat Komplain").run()
    assert_ok(at)
    at.button(key="admin_logout").click().run()
    assert at.session_state["role"] == "home"
    at.button(key="enter_admin").click().run()
    at.text_input(key="login_password").set_value("wrong-password")
    click_label(at, "Masuk")
    assert_ok(at)
    assert at.session_state["role"] == "admin_login"
    assert not at.radio
    at.text_input(key="login_password").set_value(TEST_PASSWORD)
    click_label(at, "Masuk")
    assert_ok(at)
    assert at.session_state["role"] == "admin"

def test_admin_history_real_records():
    record = portal_store.save_complaint("test-conversation", "Kasus sintetis", {"category":"C03","source_ids":["RESP-015"],"response_time":2}, "Respons contoh", True)
    portal_store.save_feedback(record, "test-conversation", "Membantu")
    at = app()
    at.radio(key="page").set_value("Dashboard").run()
    assert_ok(at)
    assert at.metric[0].value == "1"
    at.button(key="dashboard_history").click().run()
    assert_ok(at)
    assert len(at.dataframe[0].value) == 1
    at.selectbox(key="history_category").set_value("C01").run()
    assert_ok(at)
    assert not at.dataframe

def test_storage_password_and_session_scoping():
    assert portal_store.initialize_admin(TEST_PASSWORD)
    assert not portal_store.initialize_admin("another-passphrase")
    assert not portal_store.verify_admin("admin", "bad")
    assert portal_store.verify_admin("admin", TEST_PASSWORD)
    assert portal_store.change_password(TEST_PASSWORD, "updated-passphrase")
    assert not portal_store.verify_admin("admin", TEST_PASSWORD)
    assert portal_store.verify_admin("admin", "updated-passphrase")
    record = portal_store.save_complaint("s1", "private input", {"category":"OOD"}, "private response")
    portal_store.save_feedback(record, "s2", "Membantu")
    row = portal_store.list_complaints()[0]
    assert row["query"] == row["response"] == row["feedback"] == ""

def test_ticket_complete_workflow():
    from src import ticket_store
    at = landing()
    portal_store.initialize_admin(TEST_PASSWORD)
    at.button(key="enter_customer").click().run()
    answer = dict(category="C03", first_response="Mohon maaf atas kerusakan barang. Mohon berikan nomor resi Anda.",
                  explanation="Barang rusak", information_needed=["Kondisi barang"],
                  source_ids=["RESP-015"], sources=[], response_time=1.0)
    with patch("src.rag_pipeline.ask", return_value=answer) as ask:
        at.button(key="customer_quick_2").click().run()
        assert_ok(at)
        assert ask.call_count == 1
        at.chat_input[0].set_value("SIM-000001 Barang retak.").run()
        assert_ok(at)
        assert ask.call_count == 1
        assert next(x for x in at.text_input if x.label == "Nomor referensi pengiriman").value == "SIM-000001"
        next(x for x in at.checkbox if x.label.startswith("Saya menyetujui")).set_value(True)
        click_label(at, "Kirim Komplain")
        assert_ok(at)
        receipt = at.session_state["messages"][-1]["ticket_receipt"]
        number, code = receipt
        assert ticket_store.get_customer_ticket(number, "bad-code") is None
        t = ticket_store.get_customer_ticket(number, code)
        assert t["status"] == ticket_store.WAIT
        assert "access_hash" not in t and "draft" not in t
        at.button(key="open_new_ticket").click().run()
        assert_ok(at)
        assert at.session_state["customer_view"] == "tickets"
        at.button(key="customer_exit").click().run()
        assert not at.session_state.get("ticket_access")
        at.button(key="enter_admin").click().run()
        at.text_input(key="login_password").set_value(TEST_PASSWORD)
        click_label(at, "Masuk")
        at.radio(key="page").set_value("Tiket Komplain").run()
        assert_ok(at)
        assert len(at.dataframe[0].value) == 1
        at.button(key="ticket_open_ai").click().run()
        assert_ok(at)
        assert ask.call_count == 2
        assert "SIM-" not in ask.call_args.args[0]
        assert code not in ask.call_args.args[0]
        assert at.session_state["page"] == "AI Assistant"
        next(x for x in at.text_area if x.label == "Respons petugas").set_value("Mohon jelaskan kondisi kemasan pada simulasi.")
        click_label(at, "Simpan draf")
        assert_ok(at)
        assert ticket_store.get_admin_ticket(1)["draft"] == "Mohon jelaskan kondisi kemasan pada simulasi."
        assert not ticket_store.get_customer_ticket(number, code)["events"]
        next(x for x in at.text_area if x.label == "Respons petugas").set_value("Mohon jelaskan kondisi kemasan pada simulasi.")
        next(x for x in at.selectbox if x.label == "Status setelah respons dikirim").set_value(ticket_store.INFO)
        click_label(at, "Kirim respons")
        assert_ok(at)
        assert ticket_store.get_customer_ticket(number, code)["status"] == ticket_store.INFO
        at.button(key="admin_logout").click().run()
        at.button(key="enter_customer").click().run()
        at.button(key="customer_track").click().run()
        next(x for x in at.text_input if x.label == "Nomor tiket").set_value(number)
        next(x for x in at.text_input if x.label == "Kode akses tiket").set_value(code)
        click_label(at, "Lihat status")
        assert_ok(at)
        next(x for x in at.text_area if x.label.startswith("Informasi tambahan")).set_value("Kemasan penyok.")
        click_label(at, "Kirim informasi tambahan")
        assert_ok(at)
        assert ticket_store.get_customer_ticket(number, code)["status"] == ticket_store.WAIT
        assert len(ticket_store.get_customer_ticket(number, code)["events"]) == 2
        ticket_store.publish_reply(1, "Terima kasih, simulasi penanganan selesai.", ticket_store.DONE)
        at.run()
        assert_ok(at)
        assert ticket_store.get_customer_ticket(number, code)["status"] == ticket_store.DONE

def test_ticket_store_validation_and_duplicate():
    from src import ticket_store as ts
    args = ("origin", "SIM-000001", "C01", "Paket terlambat.", "Lewat estimasi.", "Mohon maaf.", ["RESP-001"])
    with pytest.raises(ValueError):
        ts.create_ticket("bad", "123456789012", *args[2:])
    with pytest.raises(ValueError):
        ts.create_ticket("bad", "SIM-000001", "OOD", *args[3:])
    number, code = ts.create_ticket(*args)
    with pytest.raises(ValueError):
        ts.create_ticket(*args)
    with pytest.raises(ValueError):
        ts.customer_followup(number, "invalid", "Detail.")
    ts.publish_reply(1, "Selesai simulasi.", ts.DONE)
    with pytest.raises(ValueError):
        ts.customer_followup(number, code, "Detail.")
    with pytest.raises(ValueError):
        ts.publish_reply(1, "Balasan lagi.", ts.WORK)
    assert len(ts.list_tickets()) == 1

def test_clarification_context():
    at = landing()
    at.button(key="enter_customer").click().run()
    a = dict(category="CLARIFY", message="Apa kendalanya?", source_ids=[], response_time=1)
    b = dict(category="C02", first_response="Mohon maaf atas kendala.", source_ids=["RESP-010"], response_time=1)
    with patch("src.rag_pipeline.ask", side_effect=[a,b]) as ask:
        at.chat_input[0].set_value("Paket saya belum ada.").run()
        at.chat_input[0].set_value("Di tracking status delivered.").run()
        assert_ok(at)
        assert "Paket saya belum ada." in ask.call_args.args[0]
        assert "Di tracking status delivered." in ask.call_args.args[0]
        assert at.session_state["messages"][-1]["answer"]["category"] == "C02"


def test_admin_ticket_automatic_retry_and_preserve_result():
    from src import ticket_store
    ticket_store.create_ticket("retry-test", "SIM-000002", "C01",
                               "Sore. Paket melewati estimasi dan belum diterima.",
                               "Barang belum sampai.", "Mohon maaf.", ["RESP-001"])
    at = app()
    at.radio(key="page").set_value("Tiket Komplain").run()
    answer = dict(category="C01", first_response="Mohon maaf atas keterlambatan paket.",
                  explanation="Paket belum diterima setelah estimasi.",
                  information_needed=["Estimasi pengiriman"], source_ids=["RESP-001"])
    with patch("src.ticket_analysis.sleep"), patch(
        "src.rag_pipeline.ask",
        side_effect=[RuntimeError("Sumber jawaban tidak dapat diverifikasi dari retrieval."), answer],
    ) as ask:
        at.button(key="ticket_open_ai").click().run()
        assert_ok(at)
        assert ask.call_count == 2
        assert at.session_state["ticket_analysis"]["category"] == "C01"
        assert at.session_state["ticket_analysis_attempts"] == 2
        assert "Mohon maaf" in at.text_area(key="ticket_reply_text_1").value
        assert not at.warning
        at.run()
        assert ask.call_count == 2
    with patch("src.ticket_analysis.sleep"), patch(
        "src.rag_pipeline.ask", side_effect=TimeoutError("test")
    ) as ask:
        at.button(key="ticket_analyze").click().run()
        assert_ok(at)
        assert ask.call_count == 2
        assert at.session_state["ticket_analysis"]["category"] == "C01"
        assert at.session_state["ticket_analysis_issue"] == "RAG_TEMPORARY"
        assert "Mohon maaf" in at.text_area(key="ticket_reply_text_1").value
        assert at.warning
        at.run()
        assert ask.call_count == 2
        assert at.warning


def test_admin_followup_recommendation_requires_manual_send():
    from src import ticket_store as ts
    number, code = ts.create_ticket("history-test", "SIM-000003", "C01",
                                    "Paket terlambat.", "Lewat estimasi.", "Mohon maaf.", ["RESP-001"])
    ts.publish_reply(1, "Mohon konfirmasi penerimaan.", ts.WORK)
    ts.customer_followup(number, code, "Paket sudah diterima.")
    at = app()
    at.radio(key="page").set_value("Tiket Komplain").run()
    answer = dict(category="C01", first_response="Terima kasih atas konfirmasinya.",
                  followup_response="Terima kasih atas konfirmasinya.",
                  explanation="Pelanggan mengonfirmasi penerimaan.", information_needed=[],
                  source_ids=["RESP-001"], recommended_status=ts.DONE,
                  status_reason="Paket telah diterima.")
    with patch("src.ticket_followup.analyze_followup", return_value=answer) as analyze:
        at.button(key="ticket_open_ai").click().run()
        assert_ok(at)
        assert analyze.call_count == 1
        assert analyze.call_args.args[0]["events"][-1]["message"] == "Paket sudah diterima."
        assert at.text_area(key="ticket_reply_text_1").value == answer["followup_response"]
        assert any("Rekomendasi status AI: Selesai" in c.value for c in at.caption)
        assert ts.get_customer_ticket(number, code)["status"] == ts.WAIT
        assert len(ts.get_customer_ticket(number, code)["events"]) == 2
        status = next(x for x in at.selectbox if x.label == "Status setelah respons dikirim")
        assert status.value == ts.WORK
        status.set_value(ts.DONE)
        click_label(at, "Kirim respons")
        assert_ok(at)
        assert ts.get_customer_ticket(number, code)["status"] == ts.DONE
        assert len(ts.get_customer_ticket(number, code)["events"]) == 3


def test_customer_chat_retries_temporary_failure_without_duplicate_history():
    at = landing()
    at.button(key="enter_customer").click().run()
    answer = dict(category="C01", first_response="Mohon maaf atas keterlambatan.",
                  explanation="Paket terlambat.", information_needed=[],
                  sources=[], source_ids=["RESP-001"], response_time=1.0)
    class ServiceUnavailable(Exception):
        code = 503
    with patch("src.ticket_analysis.sleep"), patch(
        "src.rag_pipeline.ask", side_effect=[ServiceUnavailable(), answer]
    ) as ask:
        at.button(key="customer_quick_0").click().run()
        assert_ok(at)
        assert ask.call_count == 2
        assert len(at.session_state["messages"]) == 1
        assert len(portal_store.list_complaints()) == 1
    class LimitExceeded(Exception):
        code = 429
    with patch("src.rag_pipeline.ask", side_effect=LimitExceeded()) as ask:
        at.chat_input[0].set_value("Paket saya masih belum sampai.").run()
        assert_ok(at)
        assert ask.call_count == 1
        assert len(at.session_state["messages"]) == 1
        assert len(portal_store.list_complaints()) == 1
        assert at.warning
