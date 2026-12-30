# JNE Assist AI

Asisten penanganan komplain pengiriman berbasis Retrieval-Augmented Generation (RAG) untuk proyek UAS Kecerdasan Buatan, Sistem Informasi.

**Demo online:** [jne-assist-ai.streamlit.app](https://jne-assist-ai.streamlit.app/) — deployment Streamlit Community Cloud dari branch `cloud-deploy`.

## Fitur aplikasi

| Pelanggan (tanpa akun) | Admin / Customer Service |
| --- | --- |
| Chat dengan AI untuk respons awal dan klarifikasi | Login admin dan dashboard |
| Ajukan tiket setelah kategori teridentifikasi | Riwayat komplain dan pengelolaan tiket |
| Pantau tiket menggunakan nomor dan kode akses rahasia | Analisis RAG, rekomendasi respons lanjutan dan status |
| Baca balasan CS dan tambahkan informasi | Edit/simpan draf, kirim respons dan tutup tiket |
| Berikan feedback pada respons AI | Knowledge Base, Model Evaluation dan About Project |

Kategori yang didukung:

- C01 — Keterlambatan Pengiriman
- C02 — Delivered Belum Diterima
- C03 — Kerusakan Barang

AI memberikan rekomendasi; petugas CS memutuskan tindak lanjut, mengirim respons dan menutup tiket. Aplikasi tidak terhubung ke pelacakan atau sistem operasional resmi JNE. Gunakan contoh sintetis dan referensi pengiriman format SIM-000001; jangan masukkan data pelanggan nyata.

## Dokumentasi

| Dokumen | Isi |
| --- | --- |
| [Rancangan sistem](docs/system_design.md) | Arsitektur, use case, activity, sequence, ERD, alur RAG dan status tiket |
| [Pengujian dan evaluasi](docs/validation.md) | Hasil evaluasi kuantitatif, pengujian fungsional, cakupan dan batas verifikasi |
| [Panduan pengguna](docs/user_guide.md) | Cara menggunakan portal pelanggan dan admin |
| [Data dictionary](docs/data_dictionary.md) | Struktur dataset |
| [Deployment](docs/cloud_deploy.md) | Secrets, PostgreSQL, indeks otomatis, cloud dan troubleshooting |

## Arsitektur dan dataset

- UI: Streamlit; bahasa: Python.
- LLM: Google Gemini (`gemini-3.5-flash-lite` pada konfigurasi proyek).
- Semantic search: Sentence Transformers multilingual MiniLM, LangChain dan ChromaDB.
- Penyimpanan: SQLite lokal; PostgreSQL eksternal untuk deployment yang dikonfigurasi dengan mode postgres.
- Knowledge base: 51 entri (30 contoh kasus, 3 definisi, 3 panduan informasi dan 15 template respons).
- Evaluasi: 25 skenario terpisah, tidak dimasukkan ke indeks RAG.

Tahap awal retrieval mengambil maksimal lima definisi/contoh kasus; Gemini menentukan kategori dan intent atau meminta klarifikasi. Retrieval kedua mengambil hingga dua template, satu definisi dan satu panduan berdasarkan kategori. Jawaban dihasilkan menggunakan konteks tersebut dan ID sumber diperiksa. Analisis tiket lanjutan menggunakan kategori tiket, konteks knowledge base serta riwayat tindak lanjut terbatas; AI tidak mengubah status tiket secara otomatis.

## Struktur repository

```text
app.py                  Aplikasi Streamlit
cloud_app.py            Entrypoint cloud
src/                    Preprocessing, embedding, retrieval, RAG, database
data/raw/               Knowledge base
data/processed/         Knowledge base hasil preprocessing
data/evaluation/        Dataset dan hasil evaluasi
tests/                  Pengujian otomatis dan smoke test
docs/                   Dokumentasi teknis
.streamlit/             Konfigurasi tampilan (tanpa secrets)
requirements.txt        Dependensi Python
```

## Menjalankan secara lokal

Untuk branch lokal utama `main`, gunakan entrypoint `app.py`. Untuk dokumentasi dan versi deployment terbaru, lihat branch `cloud-deploy`.

Dari root repository dengan Python 3.11:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Konfigurasikan `GOOGLE_API_KEY` dan `GEMINI_MODEL` menggunakan file `.env` lokal (jangan commit):

```dotenv
GOOGLE_API_KEY=ISI_API_KEY_MILIK_ANDA
GEMINI_MODEL=gemini-3.5-flash-lite
```

Siapkan indeks awal dan jalankan aplikasi:

```powershell
python -m src.vector_db
python -m src.retriever
python -m streamlit run app.py
```

Buka http://127.0.0.1:8501. Pengunduhan model embedding pertama membutuhkan koneksi internet dan ruang penyimpanan. Dataset sudah tersedia. Tidak perlu menjalankan `create_dataset.py` jika ingin mempertahankan dataset yang ada.

Untuk Streamlit Community Cloud, gunakan branch `cloud-deploy`, Python 3.11 dan entrypoint `cloud_app.py`. Masukkan secrets melalui pengaturan aplikasi, bukan GitHub. Lihat [panduan deployment](docs/cloud_deploy.md).

## Pengujian

```powershell
python -m pytest -q
```

Untuk smoke test Gemini (menggunakan kuota API):

```powershell
python -m tests.smoke_rag
```

Evaluasi klasifikasi dan retrieval:

```powershell
python -u -m src.evaluate --mode both
python -u -m src.evaluate_retrieval
```

Evaluasi menggunakan 25 skenario dan 15 kasus in-domain untuk evaluasi komponen retrieval. Mode baseline membandingkan klasifikasi Gemini tanpa konteks retrieval, bukan kualitas respons end-to-end. Jika layanan terganggu, lanjutkan evaluasi dengan `--retry-errors`. Gunakan `python -m src.evaluate --mode summary` untuk membuat ringkasan dari hasil yang tersedia tanpa panggilan API. Simpan salinan hasil lama jika melakukan evaluasi ulang.

Hasil yang terdokumentasi: RAG dan baseline memperoleh akurasi klasifikasi 100% pada 25 skenario sintetis. Hasil ini bersifat eksploratif, bukan bukti keunggulan RAG secara umum atau kesiapan produksi. Lihat [rincian metrik dan batasannya](docs/validation.md).

## Keamanan dan batas penggunaan

- API key, password admin, DSN PostgreSQL, database lokal dan indeks lokal tidak disimpan dalam Git.
- Password admin disimpan sebagai hash dengan salt, bukan teks asli; kode akses tiket disimpan sebagai hash.
- Kode akses pelanggan bersifat rahasia. Simpan setelah mengajukan tiket.
- Tidak ada registrasi pelanggan. Akses admin memerlukan autentikasi.
- Proyek akademik; bukan kanal resmi JNE. Tidak ada validasi resi nyata, integrasi kurir, atau pelacakan paket langsung. Draf AI memerlukan peninjauan CS.
