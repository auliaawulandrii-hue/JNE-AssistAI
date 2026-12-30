"""Ticket widgets for the existing customer and admin workspace."""
import re
import sqlite3
import pandas as pd
import streamlit as st
from src import ticket_store as store
from src.config import COMPLAINT_CATEGORIES
from src.ticket_analysis import analyze_ticket, TicketAnalysisError

def status_badge(status):
    color = {store.WAIT:"orange", store.WORK:"blue", store.INFO:"orange", store.DONE:"green"}.get(status, "gray")
    st.markdown(f":{color}-badge[{status}]")

def set_customer_view(view):
    st.session_state.customer_view = view

def open_receipt(number, code):
    st.session_state.ticket_access = (number, code)
    set_customer_view("tickets")

def customer_ticket_form(entry):
    if st.session_state.role != "customer":
        return
    answer = entry["answer"]
    if answer.get("category") not in COMPLAINT_CATEGORIES or not answer.get("first_response"):
        return
    with st.container(border=True, key="panel_ticket_customer"):
        if entry.get("ticket_receipt"):
            number, code = entry["ticket_receipt"]
            st.success("Tiket berhasil dikirim ke Customer Service.")
            st.markdown(f"### {number}")
            st.caption("Simpan nomor tiket dan kode akses berikut untuk memantau tiket.")
            st.code(code, language=None)
            st.button("Pantau tiket", key="open_new_ticket", type="primary", on_click=open_receipt, args=(number, code), use_container_width=True)
            return
        st.markdown("#### Lanjutkan ke Customer Service")
        st.caption("Kategori: " + COMPLAINT_CATEGORIES[answer["category"]])
        pref = st.session_state.get("ticket_prefill", {})
        if pref.get("origin") != entry.get("origin"):
            pref = {}
        origin = entry.get("origin")
        if not origin:
            # Older browser sessions may contain entries from the previous code.
            import secrets
            origin = entry["origin"] = secrets.token_hex(16)
        with st.form("ticket_form_" + origin):
            resi = st.text_input("Nomor referensi pengiriman", value=pref.get("resi", ""), placeholder="SIM-000001", max_chars=10, help="Gunakan format SIM- diikuti enam angka, misalnya SIM-000001. Tidak terhubung ke pelacakan resi asli.")
            details = st.text_area("Detail kendala tambahan", value=pref.get("details", ""),
                                   placeholder="Contoh: barang retak dan kardus penyok.", max_chars=600, height=100)
            consent = st.checkbox("Saya menyetujui penyimpanan keluhan untuk ditinjau petugas.")
            sent = st.form_submit_button("Kirim Komplain", type="primary", use_container_width=True)
        if sent:
            if not consent:
                st.warning("Konfirmasi penyimpanan tiket terlebih dahulu.")
                return
            try:
                receipt = store.create_ticket(origin, resi, answer["category"], entry.get("case_query", entry["query"]),
                                              details, entry.get("customer_response", answer.get("first_response", "")),
                                              answer.get("source_ids", []))
                entry["ticket_receipt"] = receipt
                st.rerun()
            except ValueError as exc:
                st.warning(str(exc))
            except sqlite3.Error:
                st.error("Tiket belum dapat disimpan. Silakan coba kembali.")


def customer_tracker(heading):
    if st.session_state.role != "customer":
        return
    heading("Pantau Tiket", "Lihat status tiket dan balasan petugas.")
    with st.expander("Cari tiket dengan nomor dan kode akses", expanded=not bool(st.session_state.get("ticket_access"))):
        with st.form("ticket_lookup"):
            left, right = st.columns(2, gap="medium")
            number = left.text_input("Nomor tiket", placeholder="CMP-000001", max_chars=16)
            code = right.text_input("Kode akses tiket", type="password", max_chars=64)
            clicked = st.form_submit_button("Lihat status", type="primary", use_container_width=True)
        if clicked:
            st.session_state.ticket_access = (number.strip(), code.strip())
    access = st.session_state.get("ticket_access")
    if not access:
        return
    try:
        ticket = store.get_customer_ticket(*access)
    except sqlite3.Error:
        st.error("Penyimpanan tiket tidak dapat diakses.")
        return
    if not ticket:
        st.warning("Nomor tiket atau kode akses tidak sesuai.")
        return
    with st.container(border=True, key="panel_ticket_summary"):
        ticket_header(ticket)
        guidance = {
            store.WAIT: "Tiket menunggu balasan petugas CS.",
            store.WORK: "Petugas sedang menangani tiket Anda.",
            store.INFO: "Baca balasan CS dan lengkapi informasi yang diminta.",
            store.DONE: "Penanganan tiket telah selesai.",
        }
        st.caption(guidance.get(ticket["status"], ""))
    with st.container(border=True, key="panel_ticket_timeline"):
        st.markdown("#### Riwayat penanganan")
        with st.expander("Keluhan & respons awal", expanded=not bool(ticket["events"])):
            initial_details(ticket, admin=False)
        if not ticket["events"]:
            st.caption("Belum ada balasan petugas.")
        for event in ticket["events"]:
            render_event(event)
    if ticket["status"] != store.DONE:
        with st.container(border=True, key="panel_ticket_followup"):
            st.markdown("#### Kirim informasi tambahan")
            with st.form("ticket_followup"):
                text = st.text_area("Informasi tambahan untuk CS", max_chars=600, height=100, label_visibility="collapsed")
                sent = st.form_submit_button("Kirim informasi tambahan", type="primary", use_container_width=True)
            if sent:
                try:
                    store.customer_followup(*access, text)
                    st.rerun()
                except ValueError as exc:
                    st.warning(str(exc))
                except sqlite3.Error:
                    st.error("Informasi belum dapat dikirim.")
    st.button("Tutup detail tiket", key="close_ticket", on_click=lambda: st.session_state.pop("ticket_access", None))


def open_admin_ticket(ticket_id):
    if st.session_state.role != "admin":
        return
    st.session_state.active_ticket = ticket_id
    st.session_state.ticket_analysis = None
    st.session_state.pop("ticket_analysis_issue", None)
    st.session_state.pop("ticket_analysis_attempts", None)
    st.session_state.ticket_auto_analyze = True
    st.session_state.page = "AI Assistant"

def clear_admin_ticket():
    st.session_state.active_ticket = None
    st.session_state.ticket_analysis = None
    st.session_state.pop("ticket_analysis_issue", None)
    st.session_state.pop("ticket_analysis_attempts", None)
    st.session_state.ticket_auto_analyze = False

def admin_ticket_page(heading):
    if st.session_state.role != "admin":
        return
    heading("Tiket Komplain", "Tinjau tiket pelanggan, status, dan tindak lanjut petugas CS.")
    try:
        tickets = store.list_tickets()
    except sqlite3.Error:
        st.error("Penyimpanan tiket belum dapat diakses.")
        return
    cols = st.columns(4)
    for col, status in zip(cols, store.STATUSES):
        col.metric(status, sum(t["status"] == status for t in tickets))
    if not tickets:
        st.info("Belum ada tiket. Tiket muncul setelah pelanggan mengirim formulir komplain.")
        return
    st.markdown("#### Daftar tiket")
    status = st.selectbox("Filter status", ["Semua", *store.STATUSES], key="ticket_filter")
    filtered = [t for t in tickets if status == "Semua" or t["status"] == status]
    if not filtered:
        st.info("Tidak ada tiket dengan status ini.")
        return
    st.dataframe(pd.DataFrame([{
        "Tiket": t["number"], "Kategori": COMPLAINT_CATEGORIES[t["category"]],
        "Referensi pengiriman": t["resi"], "Status": t["status"], "Diperbarui": t["updated_at"]
    } for t in filtered]), hide_index=True, use_container_width=True)
    selected = st.selectbox("Pilih tiket", [t["id"] for t in filtered], format_func=store.ticket_number, key="admin_ticket_selection")
    ticket = store.get_admin_ticket(selected)
    with st.container(border=True, key="panel_ticket_admin"):
        ticket_details(ticket)
        st.button("Analisis dengan AI Assistant", key="ticket_open_ai", type="primary",
                  on_click=open_admin_ticket, args=(selected,), use_container_width=True)


def ticket_header(ticket):
    left, right = st.columns([2, 1], gap="small")
    with left:
        st.markdown("### " + ticket["number"])
        st.caption(COMPLAINT_CATEGORIES[ticket["category"]])
    with right:
        status_badge(ticket["status"])
    st.caption("Referensi pengiriman: " + ticket["resi"] + " · " + ticket["created_at"])


def initial_details(ticket, admin=True):
    st.markdown("**Keluhan pelanggan**")
    st.text(ticket["complaint"])
    if ticket["details"]:
        st.markdown("**Detail tambahan**")
        st.text(ticket["details"])
    st.markdown("**Respons awal chatbot**")
    st.text(ticket["initial_response"])
    if admin:
        st.caption("Referensi awal: " + (ticket["source_ids"] or "Tidak ada"))


def render_event(event):
    with st.chat_message("user" if event["sender"] == "Pelanggan" else "assistant"):
        st.markdown("**" + event["sender"] + "**")
        st.caption(event["created_at"] + " · " + event["status"])
        st.text(event["message"])


def ticket_details(ticket):
    ticket_header(ticket)
    st.markdown("**Keluhan pelanggan**")
    st.text(ticket["complaint"])
    if ticket["details"]:
        st.markdown("**Detail tambahan**")
        st.text(ticket["details"])
    events = ticket.get("events", [])
    if events:
        st.markdown("**Tindak lanjut terakhir**")
        render_event(events[-1])
    with st.expander("Respons awal & riwayat lengkap"):
        st.markdown("**Respons awal chatbot**")
        st.text(ticket["initial_response"])
        st.caption("Referensi awal: " + (ticket["source_ids"] or "Tidak ada"))
        for event in events[:-1]:
            render_event(event)


def suggested_followup(answer):
    if answer.get("followup_response"):
        return answer["followup_response"]
    body = answer.get("first_response") or ""
    sentences = re.split(r"(?<=[.!?])\s+|\n+", body)
    safe = [s for s in sentences if not re.search(r"\b(resi|alamat|telepon|email|nama lengkap)\b", s, re.IGNORECASE)]
    intro = " ".join(safe).strip() or "Terima kasih atas informasi keluhan yang telah diberikan."
    return intro + "\n\nDetail kendala dan nomor referensi sudah tercatat. Petugas akan meninjau informasi pada tiket Anda."


def admin_ai_ticket(heading, call_backend, call_followup):
    if st.session_state.role != "admin":
        return
    heading("AI Assistant", "Analisis tiket dan susun respons lanjutan")
    st.button("← AI Assistant umum", key="ticket_general_ai", on_click=clear_admin_ticket)
    ticket_id = st.session_state.active_ticket
    try:
        ticket = store.get_admin_ticket(ticket_id)
    except sqlite3.Error:
        st.error("Tiket tidak dapat dibaca.")
        return
    if not ticket:
        st.warning("Tiket tidak tersedia.")
        return
    with st.container(border=True, key="panel_ticket_context"):
        ticket_details(ticket)
    if ticket["status"] == store.DONE:
        st.info("Tiket selesai. Riwayat tersedia untuk ditinjau.")
        return
    editor_key = f"ticket_reply_text_{ticket_id}"
    revision = (ticket["status"], tuple((e["sender"], e["created_at"], e["message"]) for e in ticket["events"]))
    auto = st.session_state.pop("ticket_auto_analyze", False)
    rerun_analysis = st.button("Analisis ulang dengan RAG", key="ticket_analyze")
    if auto or rerun_analysis:
        context = ticket["complaint"] + "\nDetail kendala: " + ticket["details"]
        extra = [e["message"] for e in ticket["events"] if e["sender"] == "Pelanggan"]
        if extra:
            context += "\nInformasi tambahan: " + " ".join(extra[-3:])
        # No resi, access code, or credentials sent to the existing backend.
        context = re.sub(r"\bSIM-\d{6}\b", "[resi simulasi]", context, flags=re.IGNORECASE)[:2800]
        previous = st.session_state.get("ticket_analysis")
        st.session_state.pop("ticket_analysis_issue", None)
        st.session_state.pop("ticket_analysis_attempts", None)
        progress = st.empty()
        with st.spinner("Menganalisis tiket menggunakan knowledge base..."):
            try:
                answer, attempts = analyze_ticket(
                    call_followup if ticket["events"] else call_backend,
                    ticket if ticket["events"] else context,
                    on_retry=lambda: progress.info("Analisis pertama belum berhasil. Mencoba kembali secara otomatis..."),
                )
                if answer.get("category") in COMPLAINT_CATEGORIES:
                    answer = dict(answer, ticket_revision=revision)
                    st.session_state.ticket_analysis = answer
                    st.session_state.ticket_analysis_attempts = attempts
                    current = st.session_state.get(editor_key, "")
                    unchanged = previous and current == suggested_followup(previous)
                    if not ticket["draft"] and (not current.strip() or unchanged):
                        st.session_state[editor_key] = suggested_followup(answer)
                else:
                    st.session_state.ticket_analysis_issue = "RAG_CATEGORY"
            except TicketAnalysisError as exc:
                st.session_state.ticket_analysis_issue = exc.code
            finally:
                progress.empty()
    issue = st.session_state.get("ticket_analysis_issue")
    if issue:
        messages = {
            "RAG_CATEGORY": "AI belum dapat memastikan kategori. Periksa detail sebelum menanggapi.",
            "RAG_CONFIG": "Konfigurasi layanan AI perlu diperiksa oleh pengelola.",
            "RAG_LIMIT": "Batas penggunaan layanan AI tercapai. Coba kembali nanti.",
            "RAG_TEMPORARY": "Layanan AI belum berhasil merespons setelah percobaan ulang otomatis.",
            "RAG_VALIDATION": "Hasil AI belum lolos validasi sumber atau format setelah percobaan ulang otomatis.",
            "RAG_UNKNOWN": "Analisis belum berhasil. Petugas dapat mencoba ulang.",
        }
        note = " Hasil analisis sebelumnya tetap ditampilkan." if st.session_state.get("ticket_analysis") else ""
        st.warning(messages.get(issue, messages["RAG_UNKNOWN"]) + note + " Petugas tetap dapat menulis respons sendiri.")
        st.caption("Kode diagnostik: " + issue)
    elif st.session_state.get("ticket_analysis_attempts") == 2:
        st.caption("Analisis berhasil setelah percobaan ulang otomatis.")
    answer = st.session_state.get("ticket_analysis")
    if answer:
        with st.container(border=True, key="panel_ticket_analysis"):
            st.markdown("#### Hasil analisis RAG")
            category = answer.get("category")
            st.caption("Kategori hasil AI: " + COMPLAINT_CATEGORIES.get(category, category))
            if category != ticket["category"]:
                st.warning("Kategori hasil analisis berbeda dari kategori awal. Tinjau sebelum mengirim.")
            if answer.get("ticket_revision") != revision:
                st.warning("Riwayat tiket berubah. Analisis ulang sebelum menggunakan rekomendasi sebelumnya.")
            else:
                st.caption("Rekomendasi status AI: " + answer.get("recommended_status", store.WORK))
                st.text(answer.get("status_reason", "Tiket baru memerlukan tindak lanjut petugas. Belum ada konfirmasi penyelesaian."))
            if answer.get("explanation"):
                st.text(answer["explanation"])
            with st.expander("Informasi yang diperlukan, sumber & draf asli AI"):
                for item in answer.get("information_needed", []):
                    st.text("• " + item)
                st.caption("Referensi: " + (", ".join(answer.get("source_ids", [])) or "Tidak ada"))
                if answer.get("first_response"):
                    st.markdown("**Draf rekomendasi AI**")
                    st.text(answer["first_response"])
    default = ticket["draft"] or (suggested_followup(answer) if answer else "")
    sources = (answer or {}).get("source_ids", []) or [x for x in ticket["draft_sources"].split("|") if x]
    if st.session_state.pop("ticket_reply_reset", None) == ticket_id:
        st.session_state[editor_key] = ""
    if editor_key not in st.session_state:
        st.session_state[editor_key] = default
    with st.container(border=True, key="panel_ticket_reply"):
        st.markdown("#### Respons lanjutan petugas")
        st.caption("Pastikan isi respons sesuai dengan informasi tiket. Jangan menyatakan paket sudah diperiksa tanpa konfirmasi.")
        with st.form(f"ticket_reply_{ticket_id}"):
            message = st.text_area("Respons petugas", key=editor_key, height=130, max_chars=3000)
            status = st.selectbox("Status setelah respons dikirim", [store.WORK, store.INFO, store.DONE])
            left, right = st.columns(2)
            save = left.form_submit_button("Simpan draf", use_container_width=True)
            send = right.form_submit_button("Kirim respons", type="primary", use_container_width=True)
        if save or send:
            try:
                if save:
                    store.save_draft(ticket_id, message, sources)
                    st.success("Draf disimpan untuk admin, belum dikirim.")
                else:
                    store.publish_reply(ticket_id, message, status)
                    st.session_state.ticket_analysis = None
                    st.session_state.pop("ticket_analysis_issue", None)
                    st.session_state.pop("ticket_analysis_attempts", None)
                    st.session_state.ticket_reply_reset = ticket_id
                    st.rerun()
            except ValueError as exc:
                st.warning(str(exc))
            except sqlite3.Error:
                st.error("Respons belum dapat disimpan.")
