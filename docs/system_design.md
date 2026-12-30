# Dokumentasi desain sistem JNE Assist AI

Dasar: implementasi branch cloud-deploy hingga commit f0816d9 (30 Desember 2026). Diagram berikut mendeskripsikan sistem yang berjalan, bukan rancangan fitur baru. Seluruh diagram menggunakan Mermaid agar dapat dilihat pada GitHub dan diedit sebagai teks.

## 1. Arsitektur sistem

```mermaid
flowchart LR
    P["Pelanggan tanpa akun"] --> UI["Streamlit UI"]
    A["Admin / Customer Service"] --> UI
    subgraph APP["Aplikasi Python"]
        ENTRY["cloud_app.py: konfigurasi dan inisialisasi"] --> UI
        UI --> RAG["rag_pipeline.py: first response"]
        UI --> F["ticket_followup.py: tindak lanjut"]
        UI --> ST["portal_store.py / ticket_store.py"]
        RAG --> RET["retriever.py"]
        F --> RET
        RAG --> LLM["llm.py"]
        F --> LLM
        UI --> EVAL["Halaman Model Evaluation"]
    end
    KB["CSV knowledge base: 51 dokumen"] --> EMB["Sentence Transformers: embedding 384 dimensi"]
    EMB --> VDB[("ChromaDB")]
    RET --> EMB
    RET --> VDB
    LLM --> GEM["Gemini API"]
    ST --> DB[("PostgreSQL melalui cloud_db.py")]
    EVAL --> RESULT["CSV dan JSON hasil evaluasi"]
```

- **Presentasi:** Streamlit dengan akses pelanggan tanpa akun dan autentikasi admin.
- **Layanan AI:** retrieval dua tahap untuk keluhan baru; retrieval dengan kategori yang sudah diketahui untuk tiket lanjutan.
- **Penyimpanan:** ChromaDB hanya untuk referensi RAG; PostgreSQL untuk akun admin, riwayat chatbot, tiket, dan peristiwa tiket. Mode localhost menggunakan SQLite; mode cloud demo dapat menggunakan SQLite sementara, bukan penyimpanan permanen.
- **Deployment:** Streamlit Community Cloud menjalankan cloud_app.py pada branch cloud-deploy. Konfigurasi sensitif dibaca dari Streamlit Secrets; indeks dibuat otomatis saat panggilan AI pertama. CSV pengujian tidak dimasukkan ke indeks.
- **Batas:** tidak ada koneksi ke sistem tracking, klaim ganti rugi, maupun sistem operasional resmi JNE. Tidak ada endpoint API publik terpisah; Streamlit memanggil fungsi Python secara langsung.

## 2. Use Case Diagram

Aktor adalah pelanggan dan administrator/CS. AI merupakan komponen internal sistem, bukan aktor manusia. Diagram gaya use case berikut memakai simpul oval untuk fungsi aplikasi.

```mermaid
flowchart LR
    P["Pelanggan"]
    A["Admin / CS"]
    subgraph S["JNE Assist AI"]
        U1(["Masuk sebagai tamu"])
        U2(["Ajukan keluhan / dapatkan first response"])
        U3(["Beri feedback chatbot"])
        U4(["Ajukan tiket"])
        U5(["Pantau tiket dengan kode akses"])
        U6(["Kirim informasi tambahan"])
        U7(["Login admin"])
        U8(["Lihat dashboard dan riwayat"])
        U9(["Pilih tiket / analisis RAG"])
        U10(["Tinjau dan simpan draf"])
        U11(["Kirim respons dan pilih status"])
        U12(["Lihat knowledge base dan evaluasi"])
        U13(["Ubah password admin"])
        U14(["AI Assistant umum"])
    end
    P --- U1
    P --- U2
    P --- U3
    P --- U4
    P --- U5
    P --- U6
    A --- U7
    A --- U8
    A --- U9
    A --- U10
    A --- U11
    A --- U12
    A --- U13
    A --- U14
```

Prasyarat: tiket hanya dapat dibuat dari respons yang memiliki kategori valid (C01–C03) dan draf. Pantau tiket memerlukan nomor tiket dan kode akses. Seluruh workspace admin memerlukan sesi login admin. Simpan draf tidak mengirim pesan ke pelanggan; Kirim respons menulis peristiwa dan status.

## 3. Activity Diagram pelanggan

```mermaid
flowchart TD
    S([Mulai]) --> HOME["Pilih akses pelanggan"]
    HOME --> CHOICE{"Keluhan baru atau pantau tiket?"}
    CHOICE -->|Keluhan| INPUT["Tulis keluhan atau pilih contoh"]
    INPUT --> AI["Chatbot menganalisis"]
    AI --> DEC{"Kategori valid?"}
    DEC -->|Klarifikasi / OOD| NOTE["Tampilkan pesan tanpa draf"]
    NOTE --> INPUT
    DEC -->|C01 / C02 / C03| RESPONSE["Tampilkan first response"]
    RESPONSE --> TICKET{"Ajukan tiket?"}
    TICKET -->|Tidak| END([Selesai])
    TICKET -->|Ya| FORM["Isi referensi SIM dan detail; setujui penyimpanan"]
    FORM --> VALID{"Valid dan belum pernah dibuat?"}
    VALID -->|Tidak| FORM
    VALID -->|Ya| SAVE["Simpan tiket Menunggu CS dan berikan kode akses"]
    SAVE --> VIEW["Pantau status dan riwayat"]
    CHOICE -->|Pantau| KEY["Isi nomor tiket dan kode akses"]
    KEY --> AUTH{"Kode sesuai?"}
    AUTH -->|Tidak| KEY
    AUTH -->|Ya| VIEW
    VIEW --> DONE{"Status Selesai?"}
    DONE -->|Ya| END
    DONE -->|Tidak| NEXT{"Kirim informasi tambahan?"}
    NEXT -->|Ya| ADD["Simpan pesan; status Menunggu CS"]
    ADD --> VIEW
    NEXT -->|Tidak| END
```

## 4. Activity Diagram admin

```mermaid
flowchart TD
    S([Mulai]) --> LOGIN["Login admin"]
    LOGIN --> AUTH{"Kredensial benar?"}
    AUTH -->|Tidak| LOGIN
    AUTH -->|Ya| DASH["Dashboard"]
    DASH --> LIST["Tiket Komplain; pilih tiket"]
    LIST --> OPEN{"Tiket sudah Selesai?"}
    OPEN -->|Ya| READ["Tinjau riwayat saja"]
    OPEN -->|Tidak| AI["Analisis RAG sesuai riwayat"]
    AI --> RESULT{"Analisis berhasil?"}
    RESULT -->|Ya| REVIEW["Baca kategori, alasan, sumber dan draf"]
    RESULT -->|Tidak| MAN["Coba ulang atau tulis sendiri"]
    REVIEW --> EDIT["Tinjau dan edit respons"]
    MAN --> EDIT
    EDIT --> SAVE{"Simpan draf atau kirim?"}
    SAVE -->|Draf| DRAFT["Simpan draf internal; status tetap"]
    DRAFT --> EDIT
    SAVE -->|Kirim| STATUS["Pilih status WORK, INFO atau DONE"]
    STATUS --> PUBLISH["Simpan respons dan status"]
    PUBLISH --> LIST
    READ --> END([Keluar])
```

## 5. Sequence Diagram first response dan pembuatan tiket

```mermaid
sequenceDiagram
    actor P as Pelanggan
    participant UI as Streamlit
    participant R as RAG Pipeline
    participant V as ChromaDB
    participant G as Gemini
    participant DB as Penyimpanan aplikasi

    P->>UI: Masukkan keluhan
    UI->>UI: Validasi input dan perlindungan dasar PII
    UI->>R: ask(query)
    R->>V: Cari 5 definisi / contoh relevan
    V-->>R: Evidence kategori
    R->>G: Klasifikasi kategori dan intent
    G-->>R: Kategori / CLARIFY / OOD
    alt Kategori C01-C03
        R->>V: Ambil 2 template, 1 definisi, 1 panduan
        V-->>R: Konteks kategori
        R->>G: Susun respons berdasarkan konteks
        G-->>R: Draf, penjelasan, sumber
        R->>R: Validasi format dan ID sumber
        R-->>UI: Hasil RAG
        UI->>DB: Catat metadata (teks sesuai persetujuan / contoh)
        UI-->>P: First response
        opt Pelanggan mengajukan tiket
            P->>UI: Referensi SIM, detail, persetujuan
            UI->>DB: create_ticket()
            DB-->>UI: Nomor tiket dan token akses
            UI-->>P: Nomor dan token sekali tampil
        end
    else CLARIFY atau OOD
        R-->>UI: Pesan tanpa draf
        UI->>DB: Catat metadata chatbot
        UI-->>P: Klarifikasi / di luar cakupan
    end
```

Untuk kegagalan yang dapat dipulihkan, lapisan aplikasi mencoba maksimal dua kali total; tidak mengulang error autentikasi atau 429. Jika kedua percobaan gagal, tampilkan pemberitahuan aman tanpa menyimpan respons sukses palsu.

## 6. Sequence Diagram tindak lanjut dan penyelesaian

```mermaid
sequenceDiagram
    actor A as Admin CS
    actor P as Pelanggan
    participant UI as Streamlit
    participant DB as Penyimpanan aplikasi
    participant R as RAG tindak lanjut
    participant V as ChromaDB
    participant G as Gemini

    A->>UI: Login dan pilih tiket
    UI->>DB: get_admin_ticket()
    DB-->>UI: Keluhan, status, riwayat
    alt Belum ada peristiwa tindak lanjut
        UI->>R: Analisis awal via rag_pipeline.ask
    else Ada peristiwa
        UI->>R: analyze_followup(ticket)
        R->>R: Redaksi referensi; 10 peristiwa terakhir
        R->>V: Ambil dokumen kategori tiket
        V-->>R: Konteks
        R->>G: Susun rekomendasi berbasis kronologi
        G-->>R: Draf, sumber, rekomendasi status
        R->>R: Validasi sumber dan bukti penyelesaian
    end
    R-->>UI: Rekomendasi
    UI-->>A: Hasil dan draf
    opt Simpan draf
        A->>UI: Simpan draf
        UI->>DB: save_draft()
    end
    A->>UI: Tinjau, pilih status, kirim respons
    UI->>DB: publish_reply()
    DB-->>UI: Status dan peristiwa tersimpan
    P->>UI: Pantau tiket dengan nomor dan kode
    UI->>DB: get_customer_ticket()
    DB-->>UI: Riwayat publik tanpa draf
    UI-->>P: Balasan dan status
    opt Ada informasi baru dan tiket belum selesai
        P->>UI: Kirim informasi tambahan
        UI->>DB: customer_followup()
        DB-->>UI: Status Menunggu CS
    end
```

AI hanya merekomendasikan. Untuk DONE, bukti harus berasal dari pesan terakhir pelanggan dan lolos pemeriksaan konservatif: C01/C02 konfirmasi penerimaan, C03 konfirmasi kendala kerusakan teratasi. Admin tetap dapat memilih status secara manual; tidak ada penutupan otomatis.

## 7. ERD fisik database relasional

```mermaid
erDiagram
    ADMINISTRATORS {
        text username PK
        bytea salt
        bytea password_hash
        integer rounds
    }
    COMPLAINTS {
        bigint id PK
        text conversation_id
        text created_at
        text category
        text query
        text response
        text source_ids
        double response_time
        integer is_example
        text feedback
    }
    COMPLAINT_TICKETS {
        bigint id PK
        text origin_key UK
        text access_hash
        text resi
        text category
        text complaint
        text details
        text initial_response
        text source_ids
        text status
        text created_at
        text updated_at
        text draft
        text draft_sources
    }
    TICKET_EVENTS {
        bigint id PK
        bigint ticket_id FK
        text sender
        text message
        text created_at
        text status
    }
    COMPLAINT_TICKETS ||--o{ TICKET_EVENTS : memiliki
```

Tipe mengikuti adapter PostgreSQL (SQLite menggunakan INTEGER, BLOB, REAL). ID PostgreSQL dihasilkan dengan BIGSERIAL. Waktu disimpan sebagai teks ISO 8601 WITA; nomor CMP diturunkan dari id dan bukan kolom tersendiri. Referensi SIM disimpan pada kolom resi, bukan nomor resi sungguhan. Kode akses asli tidak disimpan; access_hash menggunakan SHA-256 dari token acak. Draf dan referensi internal tidak ditampilkan ke pelanggan.

Relasi fisik: satu complaint_tickets memiliki nol hingga banyak ticket_events; setiap event mengacu ke satu tiket melalui ticket_id. Administrators dan complaints berdiri sendiri karena tidak ada foreign key langsung ke tiket. Origin_key unik membatasi satu tiket per respons asal, tetapi bukan FK ke complaints. Tidak ada tabel pelanggan atau kurir karena akses tamu, dan kategori disimpan sebagai kode teks. Dataset CSV dan ChromaDB bukan tabel relasional ini.

## 8. Flowchart metode RAG

```mermaid
flowchart TD
    KB["CSV 51 dokumen"] --> PRE["Validasi dan preprocessing"]
    PRE --> EMB["Embedding multilingual MiniLM L12 v2"]
    EMB --> IDX[("ChromaDB: 384 dimensi; cosine")]
    Q["Input keluhan"] --> CHECK{"Input valid?"}
    CHECK -->|Tidak| C["Pesan klarifikasi"]
    CHECK -->|Ya| R1["Retrieval tahap 1: top 5 definisi dan contoh"]
    IDX --> R1
    R1 --> GEN1["Gemini: kategori dan intent"]
    GEN1 --> D{"Kategori C01-C03?"}
    D -->|Tidak| C2["CLARIFY / OOD tanpa draf"]
    D -->|Ya| R2["Retrieval tahap 2: filter kategori"]
    IDX --> R2
    R2 --> CTX["2 template + 1 definisi + 1 panduan"]
    CTX --> GEN2["Gemini: generasi JSON"]
    GEN2 --> VAL{"Format dan sumber valid?"}
    VAL -->|Ya| OUT["Kategori, penjelasan, draf, informasi, referensi"]
    VAL -->|Tidak| ERR["Retry terbatas / pesan gagal"]
```

Parameter konfigurasi: gemini-3.5-flash-lite, temperature 0,2, maksimum keluaran 1024 token. Embedding menggunakan sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2, dimensi 384, cosine distance. Tidak ada threshold jarak terkalibrasi. Klasifikasi CLARIFY dan OOD ditentukan oleh Gemini berdasarkan prompt dan evidence, bukan threshold otomatis.

Untuk tindak lanjut, sistem tidak mengulang klasifikasi ketika kategori tiket telah diketahui. Sistem mengambil dokumen kategori tiket menggunakan keluhan, detail, dan pesan terbaru; mengirim riwayat maksimal 10 peristiwa setelah redaksi referensi; meminta JSON rekomendasi, memverifikasi sumber, dan menerapkan aturan bukti penyelesaian.

## 9. Transisi status tiket

```mermaid
stateDiagram-v2
    [*] --> WAIT: Buat tiket
    state "Menunggu CS" as WAIT
    state "Dalam penanganan" as WORK
    state "Menunggu informasi" as INFO
    state "Selesai" as DONE
    WAIT --> WORK: CS kirim respons
    WAIT --> INFO: CS kirim respons
    WAIT --> DONE: CS pilih selesai dan kirim
    WORK --> WORK: CS kirim respons
    WORK --> INFO: CS minta informasi
    WORK --> DONE: CS pilih selesai dan kirim
    INFO --> WORK: CS kirim respons
    INFO --> INFO: CS minta informasi
    INFO --> DONE: CS pilih selesai dan kirim
    WORK --> WAIT: Informasi tambahan pelanggan
    INFO --> WAIT: Informasi tambahan pelanggan
    WAIT --> WAIT: Informasi tambahan pelanggan
    DONE --> [*]
```

Draf tidak mengubah status; status Selesai tidak dapat diperbarui melalui alur tiket biasa. AI tidak mempunyai transisi status langsung.

## 10. Pemetaan implementasi

| Modul | Tanggung jawab |
|---|---|
| app.py | navigasi, role, chatbot, dashboard, knowledge base, evaluasi |
| cloud_app.py | konfigurasi cloud, inisialisasi admin, menjalankan app.py |
| src/cloud_runtime.py | validasi secrets dan indeks otomatis |
| src/preprocessing.py, src/vector_db.py | persiapan dan pembuatan indeks |
| src/embeddings.py, src/retriever.py | embedding dan semantic search |
| src/prompts.py, src/llm.py, src/rag_pipeline.py | klasifikasi, generasi JSON, validasi |
| src/ticket_followup.py, src/ticket_analysis.py | analisis riwayat, aturan rekomendasi dan retry |
| src/ticket_ui.py, src/ticket_store.py | alur tiket dan respons admin |
| src/portal_store.py, src/cloud_db.py | autentikasi, metadata, adapter database |
| src/evaluate.py, src/evaluate_retrieval.py | evaluasi RAG, baseline dan retrieval |
