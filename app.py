"""Stage 7: Streamlit UI for the existing JNE Assist AI RAG pipeline."""
import os
import base64
import re
import secrets
import sqlite3
import time
from pathlib import Path

import pandas as pd
import streamlit as st

from src import portal_store, ticket_store, ticket_ui
from src.config import (
    BASE_DIR, COMPLAINT_CATEGORIES, EMBEDDING_MODEL,
    GEMINI_MODEL, PROCESSED_DATA_PATH, TEST_DATASET_PATH, EVALUATION_RESULTS_PATH,
)

LOGO_PATH = BASE_DIR / "assets" / "jne_logo.webp"
LOGO_ICON = str(LOGO_PATH) if LOGO_PATH.is_file() else "📦"
LOGO_DATA = base64.b64encode(LOGO_PATH.read_bytes()).decode("ascii") if LOGO_PATH.is_file() else ""

st.set_page_config(page_title="JNE Assist AI", page_icon=LOGO_ICON, layout="wide")
st.markdown(
    "<style>" + (BASE_DIR / "assets" / "style.css").read_text(encoding="utf-8") + "</style>",
    unsafe_allow_html=True,
)

PAGES = ["AI Assistant", "Knowledge Base", "Model Evaluation", "About Project"]
ADMIN_PAGES = ["Dashboard", "Riwayat Komplain", "Tiket Komplain", *PAGES]
CATEGORY_LABELS = {**COMPLAINT_CATEGORIES, "CLARIFY": "Perlu klarifikasi", "OOD": "Di luar cakupan"}
CUSTOMER_PROMPTS = [
    ("Keterlambatan", "Paket melewati estimasi", "Paket saya belum sampai meskipun sudah melewati estimasi pengiriman."),
    ("Delivered belum diterima", "Status diterima, tetapi paket belum ada", "Status pengiriman saya delivered, tetapi saya belum menerima paket."),
    ("Kerusakan barang", "Paket atau isinya rusak", "Paket saya sudah diterima, tetapi barang di dalamnya rusak."),
]
SERVICE_NOTICE = "Layanan tiket mandiri · Belum terhubung ke sistem operasional dan pelacakan resmi JNE."
PROMPTS = [
    ("Keterlambatan", "Paket melewati estimasi", "Buatkan first response untuk paket yang belum sampai meskipun sudah melewati estimasi."),
    ("Delivered belum diterima", "Status diterima, paket belum ada", "Buatkan first response untuk paket berstatus delivered tetapi pelanggan belum menerima paket."),
    ("Kerusakan barang", "Paket atau isi rusak", "Buatkan first response untuk pelanggan yang menerima paket dalam kondisi rusak."),
]
KINDS = {
    "definition": "Definisi", "case_example": "Contoh kasus",
    "information_guide": "Panduan informasi", "response_template": "Template respons",
}
PERSONAL = re.compile(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}|\d(?:[\d .-]*\d){7,}")

for key, value in {"messages": [], "feedback": {}, "notice": "", "page": "Dashboard", "role": "home", "conversation_id": secrets.token_hex(16), "login_attempts": 0, "login_until": 0.0}.items():
    if key not in st.session_state:
        st.session_state[key] = value


def reset_chat():
    st.session_state.messages = []
    st.session_state.feedback = {}
    st.session_state.notice = ""
    st.session_state.page = PAGES[0]
    st.session_state.conversation_id = secrets.token_hex(16)
    st.session_state.customer_view = "chat"
    st.session_state.pop("ticket_access", None)
    st.session_state.pop("ticket_prefill", None)
    ticket_ui.clear_admin_ticket()


def switch_role(role):
    reset_chat()
    st.session_state.role = role
    st.session_state.page = "Dashboard"
    st.session_state.login_attempts = 0
    st.session_state.login_until = 0.0


def set_feedback(index, label):
    st.session_state.feedback[index] = label
    if st.session_state.role == "customer":
        entry = st.session_state.messages[index]
        if entry.get("record_id") is not None:
            try:
                portal_store.save_feedback(entry["record_id"], st.session_state.conversation_id, label)
            except sqlite3.Error:
                st.session_state.notice = "Feedback tersimpan dalam sesi, tetapi penyimpanan lokal gagal."


def read_csv(path):
    try:
        return pd.read_csv(path, encoding="utf-8-sig", dtype=str, keep_default_na=False)
    except (OSError, UnicodeError, pd.errors.ParserError, pd.errors.EmptyDataError):
        st.warning("Data belum tersedia atau tidak dapat dibaca.")
        return pd.DataFrame()


def heading(title, description):
    # Pair the compact mark with the page title rather than using a separate column.
    logo = (
        f'<div class="jne-header-logo"><img src="data:image/webp;base64,{LOGO_DATA}" alt="JNE Express"></div>'
        '<span class="jne-header-divider" aria-hidden="true"></span>'
        if LOGO_DATA else ""
    )
    st.markdown(
        f'<div class="jne-page-heading"><div class="jne-heading-line">{logo}'
        f'<h1>{title}</h1></div><p>{description}</p></div>',
        unsafe_allow_html=True,
    )


def sidebar():
    with st.sidebar:
        st.markdown(
            '<div class="brand"><span>JNE</span> Assist AI</div>'
            '<div class="brand-sub">Admin · Customer Service</div>',
            unsafe_allow_html=True,
        )
        st.button("＋ New Chat", key="new_chat", on_click=reset_chat, use_container_width=True)
        st.markdown('<div class="nav-label">WORKSPACE</div>', unsafe_allow_html=True)
        st.radio("Navigasi", ADMIN_PAGES, key="page", label_visibility="collapsed")
        st.button("Keluar / pilih akses", key="admin_logout", on_click=switch_role, args=("home",), use_container_width=True)
        if st.session_state.messages:
            with st.expander("Riwayat sesi"):
                for entry in st.session_state.messages[-5:]:
                    st.caption(entry["query"][:58] + ("…" if len(entry["query"]) > 58 else ""))


def call_backend(query):
    from src.cloud_runtime import is_cloud, ensure_index
    if is_cloud():
        ensure_index()
    from src.rag_pipeline import ask
    return ask(query)


def call_ticket_followup(ticket):
    from src.cloud_runtime import is_cloud, ensure_index
    if is_cloud():
        ensure_index()
    from src.ticket_followup import analyze_followup
    return analyze_followup(ticket)


def submit(query, *, is_example=False, save_text=False):
    query = query.strip()
    st.session_state.notice = ""
    if not query:
        return
    if PERSONAL.search(query):
        st.session_state.notice = "Hapus nomor resi, telepon, email, dan data pribadi. Pesan tidak disimpan atau dikirim."
        return
    if len(query) > 3000:
        st.session_state.notice = "Ringkas komplain hingga 3000 karakter."
        return
    backend_query = query
    if st.session_state.role == "customer":
        prior = st.session_state.messages[-1] if st.session_state.messages else None
        sim = re.search(r"\bSIM-\d{6}\b", query, re.IGNORECASE)
        if sim:
            if prior and prior["answer"].get("category") in COMPLAINT_CATEGORIES and prior["answer"].get("first_response"):
                if not prior.get("origin"):
                    prior["origin"] = secrets.token_hex(16)
                st.session_state.ticket_prefill = {"origin": prior["origin"], "resi": sim.group().upper(),
                                                   "details": (query[:sim.start()] + query[sim.end():]).strip(" ,.;:")[:600]}
                st.session_state.notice = "Nomor referensi diterima. Lengkapi formulir tiket di bawah."
            else:
                st.session_state.notice = "Ceritakan kendala pengiriman terlebih dahulu, lalu isi formulir tiket."
            return
        if prior and prior["answer"].get("category") == "CLARIFY":
            backend_query = (prior.get("case_query", prior["query"]) + "\nDetail tambahan: " + query)[-2800:]
    with st.spinner("Mencari kategori dan template respons yang relevan…"):
        try:
            from src.ticket_analysis import analyze_ticket
            result, _ = analyze_ticket(call_backend, backend_query)
        except Exception:
            st.session_state.notice = "Respons belum dapat dihasilkan. Periksa koneksi internet, kuota Gemini, atau indeks knowledge base, lalu coba kembali."
            return
    entry = {"query": query, "answer": result}
    if st.session_state.role == "customer":
        entry.update(origin=secrets.token_hex(16), case_query=backend_query, customer_response=customer_text(result))
        try:
            entry["record_id"] = portal_store.save_complaint(
                st.session_state.conversation_id, query, result, customer_text(result),
                is_example=is_example, save_text=save_text,
            )
        except sqlite3.Error:
            st.session_state.notice = "Respons berhasil dibuat, tetapi riwayat lokal tidak dapat disimpan."
    st.session_state.messages.append(entry)


def render_answer(answer, index):
    category = answer.get("category", "")
    with st.chat_message("assistant", avatar=LOGO_ICON):
        if category in COMPLAINT_CATEGORIES:
            st.markdown("**Kategori komplain**")
            st.markdown(f":blue-badge[{category} · {COMPLAINT_CATEGORIES[category]}]")
        elif category == "CLARIFY":
            st.warning("Perlu klarifikasi")
        elif category == "OOD":
            st.info("Di luar cakupan")
        if answer.get("message"):
            st.text(answer["message"])
        if answer.get("first_response"):
            st.markdown("**Rekomendasi first response**")
            st.code(answer["first_response"], language=None, wrap_lines=True)
            st.caption("Tinjau draf sebelum disalin atau dikirim.")
        if answer.get("explanation") or answer.get("information_needed"):
            with st.expander("Analisis kasus & informasi yang diperlukan"):
                if answer.get("explanation"):
                    st.text(answer["explanation"])
                for item in answer.get("information_needed", []):
                    st.text("• " + item)
        sources = answer.get("sources", [])
        if sources:
            with st.expander(f"Referensi knowledge base · {len(sources)} dokumen"):
                for source in sources:
                    st.markdown(f"**{source['id']}** · {KINDS.get(source.get('document_type'), 'Dokumen')}")
                    st.text(source.get("content", ""))
                st.caption("Sumber: knowledge base contoh, bukan SOP resmi perusahaan.")
        if answer.get("response_time") is not None:
            st.caption(f"Waktu respons: {answer['response_time']:.2f} detik")
        left, right = st.columns(2)
        left.button("👍 Membantu", key=f"good_{index}", on_click=set_feedback, args=(index, "Membantu"), use_container_width=True)
        right.button("👎 Perlu perbaikan", key=f"bad_{index}", on_click=set_feedback, args=(index, "Perlu perbaikan"), use_container_width=True)
        if index in st.session_state.feedback:
            st.caption("Feedback sesi: " + st.session_state.feedback[index])


def assistant_page():
    if st.session_state.get("active_ticket") is not None:
        ticket_ui.admin_ai_ticket(heading, call_backend, call_ticket_followup)
        return
    heading("AI Assistant", "Analisis komplain dan siapkan draf respons CS")
    if not st.session_state.messages:
        st.markdown(
            '<div class="hero"><h2>Siapkan respons komplain</h2>'
            '<p>Tulis kasus atau pilih contoh. AI akan mencari kategori dan template yang relevan.</p>'
            '</div>', unsafe_allow_html=True,
        )
        st.markdown("#### Contoh komplain")
        cols = st.columns(3, gap="medium")
        for i, (label, description, prompt) in enumerate(PROMPTS):
            with cols[i]:
                with st.container(border=True, key=f'panel_quick_{i}'):
                    st.markdown(f"**{label}**")
                    st.caption(description)
                    if st.button("Gunakan contoh", key=f"quick_{i}", use_container_width=True):
                        submit(prompt)
                        st.rerun()
    else:
        with st.expander("Contoh komplain"):
            for i, (label, description, prompt) in enumerate(PROMPTS):
                if st.button(label, key=f"quick_{i}", use_container_width=True):
                    submit(prompt)
                    st.rerun()
    if st.session_state.notice:
        st.warning(st.session_state.notice)
    for index, entry in enumerate(st.session_state.messages):
        with st.chat_message("user"):
            st.text(entry["query"])
        render_answer(entry["answer"], index)
    query = st.chat_input("Tulis komplain atau permintaan first response…", key="chat_input")
    if query:
        submit(query)
        st.rerun()


def knowledge_page():
    heading("Knowledge Base", "Telusuri dokumen yang digunakan sebagai rujukan RAG.")
    df = read_csv(PROCESSED_DATA_PATH)
    if df.empty:
        return
    metrics = st.columns(4)
    metrics[0].metric("Total dokumen", len(df))
    metrics[1].metric("Kategori komplain", df["category_id"].nunique())
    metrics[2].metric("Template respons", int((df.document_type == "response_template").sum()))
    metrics[3].metric("Contoh kasus", int((df.document_type == "case_example").sum()))
    with st.container(border=True, key='panel_2'):
        st.markdown("#### Dokumen")
        c1, c2, c3 = st.columns([1, 1, 1.4])
        categories = {"Semua kategori": None, **{f"{k} – {v}": k for k, v in COMPLAINT_CATEGORIES.items()}}
        kinds = {"Semua jenis": None, **{v: k for k, v in KINDS.items()}}
        cat = c1.selectbox("Kategori", list(categories), key="kb_category")
        kind = c2.selectbox("Jenis dokumen", list(kinds), key="kb_kind")
        search = c3.text_input("Cari isi atau ID dokumen", key="kb_search", placeholder="Contoh: RESP-001")
        filtered = df.copy()
        if categories[cat]:
            filtered = filtered[filtered.category_id == categories[cat]]
        if kinds[kind]:
            filtered = filtered[filtered.document_type == kinds[kind]]
        if search.strip():
            filtered = filtered[filtered[["id", "content", "category_name"]].apply(
                lambda col: col.str.contains(search.strip(), case=False, regex=False)
            ).any(axis=1)]
        st.caption(f"Menampilkan {len(filtered)} dari {len(df)} dokumen.")
        display = filtered[["id", "category_name", "document_type", "content", "validation_status"]].copy()
        display["document_type"] = display["document_type"].map(KINDS).fillna(display["document_type"])
        display.columns = ["ID", "Kategori", "Jenis", "Isi dokumen", "Validasi"]
        st.dataframe(display, hide_index=True, use_container_width=True, height=420)
        if not filtered.empty:
            selected = st.selectbox("Baca dokumen lengkap", filtered.id.tolist(), key="kb_detail")
            row = filtered[filtered.id == selected].iloc[0]
            st.markdown(f"**{row['id']} · {row['category_name']}**")
            st.text(row["content"])
            st.caption(f"Sumber: {row['source']} · Status validasi: {row['validation_status']}")
    st.info("Dokumen contoh dalam knowledge base bukan SOP resmi JNE.")


def evaluation_page():
    heading("Model Evaluation", "Pantau kesiapan dataset pengujian dan hasil evaluasi aktual.")
    df = read_csv(TEST_DATASET_PATH)
    results = read_csv(EVALUATION_RESULTS_PATH) if EVALUATION_RESULTS_PATH.is_file() else pd.DataFrame()
    cols = st.columns(4)
    cols[0].metric("Skenario pengujian", len(df))
    cols[1].metric("Hasil tercatat", len(results))
    comparable = {"expected_category", "predicted_category"}.issubset(results.columns) and not results.empty
    if comparable:
        valid = results[(results.expected_category != "") & (results.predicted_category != "")]
        accuracy = f"{(valid.expected_category == valid.predicted_category).mean():.1%}" if not valid.empty else "—"
    else:
        accuracy = "—"
    cols[2].metric("Akurasi kategori", accuracy)
    durations = pd.to_numeric(results["response_time"], errors="coerce").dropna() if "response_time" in results else pd.Series(dtype=float)
    cols[3].metric("Rata-rata respons", f"{durations.mean():.2f} s" if len(durations) else "—")
    if results.empty:
        st.info("Belum ada hasil evaluasi. Metrik akan ditampilkan setelah pengujian selesai.")
    else:
        st.caption("Metrik dihitung dari hasil yang tersedia; jika terdapat beberapa mode, angka agregat mencakup seluruh mode.")
        st.dataframe(results, hide_index=True, use_container_width=True)
    if not df.empty and "scenario_type" in df:
        with st.container(border=True, key='panel_3'):
            st.markdown("#### Distribusi skenario pengujian")
            distribution = df.scenario_type.value_counts().rename("Jumlah").to_frame()
            st.bar_chart(distribution, color="#D71920")
            st.dataframe(distribution.reset_index().rename(columns={"scenario_type": "Jenis skenario"}), hide_index=True, use_container_width=True)
    with st.container(border=True, key='panel_4'):
        st.markdown("#### Rencana evaluasi Tahap 8")
        st.markdown("- Ketepatan klasifikasi kategori\n- Kesesuaian first response dengan rujukan\n- Validitas referensi retrieval\n- Waktu respons, klarifikasi, dan penolakan di luar cakupan\n- Perbandingan metode sesuai skenario evaluasi")


def about_page():
    heading("About Project", "JNE Assist AI · Final Project Kecerdasan Buatan")
    st.markdown(
        '<div class="hero"><div class="hero-eyebrow">RETRIEVAL-AUGMENTED GENERATION</div>'
        '<h2>Asisten first response berbasis kategori komplain</h2>'
        '<p>Chatbot pelanggan untuk respons awal otomatis dan asisten CS untuk meninjau kategori serta referensi.</p></div>',
        unsafe_allow_html=True,
    )
    with st.container(border=True, key='panel_5'):
        st.markdown("#### Cara kerja")
        st.markdown("**1. Input komplain** → **2. Retrieval kategori** → **3. Retrieval template** → **4. Gemini** → **5. Validasi sumber & respons**")
        st.caption("Model embedding mencari dokumen semantik pada ChromaDB. Gemini menentukan kategori dan menyusun jawaban dari konteks yang telah diambil.")
    left, right = st.columns(2)
    with left:
        with st.container(border=True, key='panel_6'):
            st.markdown("#### Teknologi")
            st.markdown("- Python & Streamlit\n- LangChain & ChromaDB\n- Sentence Transformers\n- Google Gemini")
            st.caption("Model Gemini: " + GEMINI_MODEL)
            st.caption("Embedding: " + EMBEDDING_MODEL)
    with right:
        with st.container(border=True, key='panel_7'):
            st.markdown("#### Cakupan komplain")
            for code, name in COMPLAINT_CATEGORIES.items():
                st.markdown(f"- **{code}** · {name}")
    with st.container(border=True, key='panel_8'):
        st.markdown("#### Batasan penggunaan")
        st.markdown("- Mendukung respons awal pelanggan dan tindak lanjut petugas CS.\n- Tiket tersimpan lokal. Sistem ini belum terhubung dengan pelacakan resi atau sistem operasional resmi JNE.\n- Knowledge base menggunakan data contoh; hindari memasukkan informasi pribadi.\n- Riwayat chat tersedia selama sesi. Isi chat disimpan hanya dengan izin pelanggan; metadata dan feedback dicatat lokal.")


def auth_header(login=False):
    # Share the full-screen brand and courier illustration only between the two pre-login screens.
    logo = (
        f'<span class="landing-logo"><img src="data:image/webp;base64,{LOGO_DATA}" alt="JNE Express"></span>'
        if LOGO_DATA else ""
    )
    landing_css = (BASE_DIR / "assets" / "landing.css").read_text(encoding="utf-8")
    hero_path = BASE_DIR / "assets" / "delivery_mascot_scene.webp"
    hero_style = ""
    if hero_path.is_file():
        hero_data = base64.b64encode(hero_path.read_bytes()).decode("ascii")
        hero_style = f'[data-testid="stAppViewContainer"]:has(.jne-landing-brand){{--landing-hero-image:url(data:image/webp;base64,{hero_data});}}'
    brand_class = "jne-landing-brand jne-login-mark" if login else "jne-landing-brand"
    st.markdown(
        f'<style>{landing_css}{hero_style}</style><div class="{brand_class}">{logo}'
        '<span class="landing-brand-name">JNE <strong>Assist AI</strong></span></div>',
        unsafe_allow_html=True,
    )


def landing_page():
    auth_header()
    with st.container(key="landing_layout"):
        st.markdown(
            '<section class="landing-intro">'
            '<div class="landing-headline" role="heading" aria-level="1">Butuh bantuan <span class="landing-title-accent">pengiriman?</span></div>'
            '<div class="landing-description">Ceritakan kendala paket Anda. Dapatkan respons awal dari AI, ajukan tiket, dan pantau tindak lanjut petugas CS.</div>'
            '</section>',
            unsafe_allow_html=True,
        )
        customer, admin = st.columns([1, 1], gap="medium", vertical_alignment="top")
        with customer:
            with st.container(key="landing_customer"):
                st.markdown(
                    '<div class="landing-role-header"><div class="landing-role-title" role="heading" aria-level="2">Pelanggan</div><span class="landing-access-label">Tanpa akun</span></div>'
                    '<div class="landing-role-description">Ajukan keluhan dan pantau tiket pengiriman Anda.</div>',
                    unsafe_allow_html=True,
                )
                st.button("Masuk sebagai Pelanggan", key="enter_customer", type="primary",
                          on_click=switch_role, args=("customer",), use_container_width=True)
        with admin:
            with st.container(key="landing_admin"):
                st.markdown(
                    '<div class="landing-role-header"><div class="landing-role-title" role="heading" aria-level="2">Admin / CS</div><span class="landing-access-label">Khusus petugas</span></div>'
                    '<div class="landing-role-description">Kelola tiket dan rekomendasi balasan AI.</div>',
                    unsafe_allow_html=True,
                )
                st.button("Login Admin", key="enter_admin", on_click=switch_role,
                          args=("admin_login",), use_container_width=True)
    st.caption(SERVICE_NOTICE)
    if os.getenv("JNE_CLOUD_MODE") == "1" and os.getenv("JNE_STORAGE_MODE") == "sqlite_demo":
        st.caption("Penyimpanan sementara: tiket dapat hilang ketika server dimulai ulang.")


def login_page():
    auth_header(login=True)
    st.button("← Kembali ke pilihan akses", key="login_back", on_click=switch_role, args=("home",))
    with st.container(key="portal_login"):
        st.markdown(
            '<div class="login-intro"><div class="login-headline" role="heading" aria-level="1">Masuk ke <span>workspace.</span></div>'
            '<div class="login-description">Akses khusus petugas Customer Service.</div></div>',
            unsafe_allow_html=True,
        )
        try:
            exists = portal_store.admin_exists()
        except sqlite3.Error:
            st.error("Penyimpanan lokal tidak dapat diakses.")
            return
        if not exists:
            if os.getenv("JNE_CLOUD_MODE") == "1" or st.get_option("server.address") not in ("127.0.0.1", "localhost", "::1"):
                st.error("Inisialisasi admin hanya dapat dilakukan pada server lokal.")
                return
            st.subheader("Buat password admin")
            st.caption("Pengaturan awal satu kali pada komputer lokal. Username: admin. Buat password 10–128 karakter.")
            with st.form("setup_admin"):
                password = st.text_input("Password baru", type="password", key="setup_password", max_chars=128)
                confirm = st.text_input("Konfirmasi password", type="password", key="setup_confirm", max_chars=128)
                done = st.form_submit_button("Simpan password dan masuk", type="primary", use_container_width=True)
            if done:
                if password != confirm or not portal_store.valid_password(password):
                    st.error("Password harus 10–128 karakter dan konfirmasi harus sama.")
                elif portal_store.initialize_admin(password):
                    switch_role("admin")
                    st.rerun()
                else:
                    st.warning("Admin sudah disiapkan. Silakan login.")
                    st.rerun()
            return
        with st.form("login_admin"):
            username = st.text_input("Username", value="admin", key="login_username", max_chars=50)
            password = st.text_input("Password", type="password", key="login_password", max_chars=128)
            done = st.form_submit_button("Masuk", type="primary", use_container_width=True)
        if done:
            if time.monotonic() < st.session_state.login_until:
                st.error("Terlalu banyak percobaan. Tunggu 30 detik sebelum mencoba kembali.")
            elif portal_store.verify_admin(username.strip(), password):
                switch_role("admin")
                st.rerun()
            else:
                st.session_state.login_attempts += 1
                if st.session_state.login_attempts >= 5:
                    st.session_state.login_until = time.monotonic() + 30
                    st.session_state.login_attempts = 0
                st.error("Username atau password tidak sesuai.")


def customer_text(answer):
    category = answer.get("category")
    if category == "CLARIFY":
        body = answer.get("message") or "Mohon ceritakan kendala paket Anda dengan lebih lengkap."
        if re.search(r"\b(resi|alamat|telepon|email)\b", body, re.IGNORECASE):
            body = "Mohon jelaskan kendala paket: apakah sudah melewati estimasi, berstatus diterima tetapi belum sampai, atau barang rusak?"
        return body + "\n\nBerikan detail kendala tambahan tanpa data pribadi."
    if category == "OOD":
        return answer.get("message") or "Mohon maaf, pertanyaan tersebut di luar cakupan bantuan ini."
    body = answer.get("first_response") or answer.get("explanation") or answer.get("message") or ""
    if answer.get("first_response") and category in COMPLAINT_CATEGORIES:
        # Keep safe sentences from the generated response; collect simulated resi only in the local ticket form.
        sentences = re.split(r"(?<=[.!?])\s+|\n+", body)
        safe = [s for s in sentences if not re.search(r"\b(resi|alamat|telepon|email|nama lengkap)\b", s, re.IGNORECASE)]
        body = " ".join(safe).strip() or "Mohon maaf atas kendala pengiriman yang Anda alami."
        return body + "\n\nUntuk meneruskan keluhan kepada petugas CS, lengkapi formulir tiket di bawah."
    return body or "Mohon hubungi petugas CS untuk bantuan lebih lanjut."


def customer_sidebar():
    with st.sidebar:
        st.markdown('<div class="brand"><span>JNE</span> Assist AI</div>'
                    '<div class="brand-sub">Layanan pelanggan</div>', unsafe_allow_html=True)
        st.button("＋ Percakapan baru", key="customer_new_chat", on_click=reset_chat, use_container_width=True)
        st.button("Pantau tiket", key="customer_track", on_click=ticket_ui.set_customer_view, args=("tickets",), use_container_width=True)
        if st.session_state.get("customer_view") == "tickets":
            st.button("← Kembali ke chatbot", key="customer_chat_back", on_click=ticket_ui.set_customer_view, args=("chat",), use_container_width=True)
        if st.session_state.messages:
            st.caption(f"{len(st.session_state.messages)} pesan dalam sesi")
        st.button("← Kembali ke pilihan akses", key="customer_exit", on_click=switch_role,
                  args=("home",), use_container_width=True)


def customer_page():
    customer_sidebar()
    if st.session_state.get("customer_view") == "tickets":
        ticket_ui.customer_tracker(heading)
        return
    heading("Bantuan Pengiriman", "Chatbot pelanggan")
    if not st.session_state.messages:
        st.markdown('<div class="hero"><h2>Ada kendala dengan paket Anda?</h2>'
                    '<p>Ceritakan keluhan Anda untuk mendapat respons awal dan mengajukan tiket kepada CS.</p></div>', unsafe_allow_html=True)
        st.markdown("#### Coba contoh keluhan")
        for i, (col, example) in enumerate(zip(st.columns(3, gap="medium"), CUSTOMER_PROMPTS)):
            label, description, query = example
            with col:
                with st.container(border=True, key=f"panel_quick_customer_{i}"):
                    st.markdown(f"**{label}**")
                    st.caption(description)
                    if st.button("Coba contoh", key=f"customer_quick_{i}", use_container_width=True):
                        submit(query, is_example=True, save_text=True)
                        st.rerun()
    with st.container(key="privacy_controls"):
        st.caption("Jaga privasi Anda. Jangan masukkan nama, alamat, email, telepon, atau resi asli.")
        save_text = st.checkbox("Izinkan petugas meninjau isi percakapan",
                                key="customer_save_text", value=False,
                                help="Metadata dan feedback dicatat lokal. Tanpa izin, isi chat bebas tidak disimpan. Contoh keluhan dapat ditinjau admin; pengajuan tiket memerlukan persetujuan terpisah.")
    if st.session_state.notice:
        st.warning(st.session_state.notice)
    for index, entry in enumerate(st.session_state.messages):
        with st.chat_message("user"):
            st.text(entry["query"])
        with st.chat_message("assistant", avatar=LOGO_ICON):
            response = customer_text(entry["answer"])
            # The ticket card below already explains the next action.
            response = response.replace("\n\nUntuk meneruskan keluhan kepada petugas CS, lengkapi formulir tiket di bawah.", "")
            st.text(response)
            if index in st.session_state.feedback:
                st.caption("Feedback: " + st.session_state.feedback[index])
            else:
                left, right, _ = st.columns([1, 1.35, 1.65], gap="small")
                left.button("👍 Membantu", key=f"customer_good_{index}", on_click=set_feedback, args=(index, "Membantu"), use_container_width=True)
                right.button("👎 Perlu perbaikan", key=f"customer_bad_{index}", on_click=set_feedback, args=(index, "Perlu perbaikan"), use_container_width=True)
    if st.session_state.messages:
        ticket_ui.customer_ticket_form(st.session_state.messages[-1])
    query = st.chat_input("Tuliskan keluhan pengiriman Anda…", key="customer_chat")
    if query:
        submit(query, save_text=save_text)
        st.rerun()


def complaint_frame():
    try:
        return pd.DataFrame(portal_store.list_complaints())
    except sqlite3.Error:
        st.warning("Riwayat lokal belum dapat dibaca.")
        return pd.DataFrame()


def dashboard_page():
    heading("Dashboard", "Pantau aktivitas layanan pelanggan dan penanganan komplain")
    df = complaint_frame()
    cols = st.columns(4)
    cols[0].metric("Respons pelanggan", len(df))
    cols[1].metric("Komplain terklasifikasi", int(df.category.isin(COMPLAINT_CATEGORIES).sum()) if not df.empty else 0)
    cols[2].metric("Perlu klarifikasi", int((df.category == "CLARIFY").sum()) if not df.empty else 0)
    cols[3].metric("Feedback membantu", int((df.feedback == "Membantu").sum()) if not df.empty else 0)
    if df.empty:
        st.info("Belum ada aktivitas chatbot pelanggan. Hasil aktual akan muncul setelah pelanggan mengirim keluhan.")
    else:
        with st.container(border=True, key="dashboard_chart"):
            st.markdown("#### Distribusi komplain")
            counts = df.category.map(CATEGORY_LABELS).fillna(df.category).value_counts().rename("Jumlah").to_frame()
            st.bar_chart(counts, color="#D71920")
            st.caption("Termasuk keluhan dari fitur contoh.")
    st.markdown("#### Ruang kerja")
    l, m, r = st.columns(3, gap="medium")
    l.button("Kelola tiket komplain", key="dashboard_tickets", type="primary", on_click=lambda: setattr(st.session_state, "page", "Tiket Komplain"), use_container_width=True)
    m.button("Lihat riwayat komplain", key="dashboard_history", on_click=lambda: setattr(st.session_state, "page", "Riwayat Komplain"), use_container_width=True)
    r.button("Buka AI Assistant", key="dashboard_assistant", on_click=lambda: setattr(st.session_state, "page", "AI Assistant"), use_container_width=True)
    with st.expander("Pengaturan password admin"):
        with st.form("change_admin_password"):
            current = st.text_input("Password sekarang", type="password", max_chars=128)
            new = st.text_input("Password baru (10–128 karakter)", type="password", max_chars=128)
            confirm = st.text_input("Konfirmasi password baru", type="password", max_chars=128)
            clicked = st.form_submit_button("Ubah password")
        if clicked:
            if new != confirm or not portal_store.valid_password(new):
                st.error("Password baru dan konfirmasi tidak sesuai dengan ketentuan.")
            elif portal_store.change_password(current, new):
                st.success("Password admin berhasil diperbarui.")
            else:
                st.error("Password sekarang tidak sesuai.")


def history_page():
    heading("Riwayat Komplain", "Aktivitas chatbot pelanggan yang tercatat di penyimpanan lokal.")
    df = complaint_frame()
    if df.empty:
        st.info("Belum ada riwayat.")
        return
    cat = st.selectbox("Kategori", ["Semua", *CATEGORY_LABELS], key="history_category",
                       format_func=lambda x: CATEGORY_LABELS.get(x, x))
    filtered = df if cat == "Semua" else df[df.category == cat]
    st.caption(f"{len(filtered)} dari {len(df)} respons. Waktu WITA. Teks bebas hanya tersedia bila pelanggan mengizinkan penyimpanan.")
    if filtered.empty:
        st.info("Tidak ada riwayat dalam kategori ini.")
        return
    view = filtered[["id", "created_at", "category", "query", "feedback", "is_example"]].copy()
    view["category"] = view.category.map(CATEGORY_LABELS).fillna(view.category)
    view["query"] = view["query"].replace("", "[Teks tidak disimpan]")
    view["is_example"] = view["is_example"].map({0: "Input pelanggan", 1: "Contoh keluhan"})
    view.columns = ["ID", "Waktu (WITA)", "Kategori", "Keluhan", "Feedback", "Jenis"]
    st.dataframe(view, hide_index=True, use_container_width=True)
    selected = st.selectbox("Detail komplain", filtered.id.tolist(), key="history_detail", format_func=lambda x: f"Komplain #{x}")
    record = filtered.loc[filtered.id == selected].iloc[0]
    with st.container(border=True, key="history_record"):
        st.markdown("**Keluhan**")
        st.text(record["query"] or "Teks keluhan tidak disimpan.")
        st.markdown("**Respons chatbot**")
        st.text(record["response"] or "Teks respons tidak disimpan.")
        st.caption("Referensi: " + (record["source_ids"] or "Tidak ada"))
        st.caption("Feedback: " + (record["feedback"] or "Belum diberikan"))
        if pd.notna(record["response_time"]):
            st.caption(f"Waktu respons: {record['response_time']:.2f} detik")


role = st.session_state.role
if role == "customer":
    customer_page()
elif role == "admin_login":
    login_page()
elif role == "admin":
    sidebar()
    {"Dashboard": dashboard_page, "Riwayat Komplain": history_page,
     "Tiket Komplain": lambda: ticket_ui.admin_ticket_page(heading),
     "AI Assistant": assistant_page, "Knowledge Base": knowledge_page,
     "Model Evaluation": evaluation_page, "About Project": about_page}[st.session_state.page]()
else:
    landing_page()
