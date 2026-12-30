
# JNE Assist AI

## Deskripsi Proyek

JNE Assist AI merupakan prototipe chatbot berbasis
Retrieval-Augmented Generation (RAG) yang dikembangkan
untuk membantu petugas Customer Service dalam memahami
jenis komplain dan menyusun rekomendasi first response.

Proyek ini dikembangkan untuk memenuhi tugas UAS
mata kuliah Kecerdasan Buatan.

## Jenis Komplain

1. Keterlambatan Pengiriman
2. Delivered Belum Diterima
3. Kerusakan Barang

## Fitur Utama yang Direncanakan

- Identifikasi jenis komplain
- Knowledge Assistant
- Rekomendasi first response
- Semantic search
- Referensi sumber jawaban
- Klarifikasi komplain
- Penanganan pertanyaan di luar domain

## Dataset

- Knowledge Base: 51 entri
- Dataset Pengujian: 25 skenario
- Total: 76 entri

## Pembuatan Dataset

Jalankan perintah:

    python create_dataset.py

## Disclaimer

Aplikasi ini merupakan prototipe akademik dan bukan
aplikasi resmi JNE.

Dataset dan template respons yang digunakan merupakan
data sintetis untuk kebutuhan proyek UAS.

Aplikasi tidak terhubung dengan sistem internal JNE
dan tidak melakukan pelacakan pengiriman secara langsung.

## Status Proyek

Dalam tahap pengembangan.

## Menjalankan backend RAG (Tahap 6)

Aktifkan virtual environment proyek. Konfigurasikan GOOGLE_API_KEY dan
GEMINI_MODEL melalui .env lokal (jangan commit file tersebut).

    python -m src.vector_db
    python -m src.retriever
    python -m src.rag_pipeline

Index menggunakan 51 dokumen sintetis; 25 skenario evaluasi tidak diindeks.
Retrieval pertama mengambil definisi/contoh kasus. Gemini menentukan kategori
atau meminta klarifikasi/menolak pertanyaan di luar cakupan. Retrieval kedua
mengambil dua template, satu definisi, dan satu panduan dengan filter kategori.
Gemini menyusun draf, dan aplikasi memeriksa bahwa ID sumber berasal dari konteks.
Skor jarak bukan probabilitas atau jaminan akurasi. Belum ada threshold terkalibrasi.

Uji otomatis (tanpa panggilan Gemini pada test_rag):

    python -m pytest tests/test_preprocessing.py tests/test_retrieval.py tests/test_rag.py -q

Smoke test integrasi (menggunakan kuota Gemini):

    python -m tests.smoke_rag

Pengujian smoke memakai contoh sintetis terpisah; bukan evaluasi final.
Pemeriksaan pola angka/email hanya perlindungan awal, bukan jaminan anonimisasi.
Jangan memasukkan data pelanggan sebenarnya. Tinjau semua draf sebelum digunakan.


## Tahap 7 — Antarmuka Streamlit

Jalankan dari root proyek dengan virtual environment aktif:

```powershell
python -m streamlit run app.py
```

Alamat lokal: `http://127.0.0.1:8501`. Halaman: AI Assistant, Knowledge Base, Model Evaluation, About Project. UI menggunakan `src.rag_pipeline.ask` yang sama dengan versi CLI. Draf respons dapat disalin dari kotak kode; riwayat dan feedback hanya selama sesi. Jangan memasukkan data pelanggan nyata. Knowledge Base membaca CSV yang sudah ada tanpa mengubahnya; Model Evaluation membaca hasil aktual bila tersedia. Pengujian UI: `python -m pytest tests/test_ui.py -q` (Gemini dimock untuk regresi UI).


## Penyempurnaan Tahap 7 — Portal pelanggan dan admin

Jalankan dengan `python -m streamlit run app.py`, buka http://127.0.0.1:8501.

- Pelanggan masuk langsung sebagai tamu tanpa akun. Chatbot menggunakan pipeline RAG yang sama dan menampilkan respons awal, bukan keluaran teknis. Setiap keluhan diproses independen; saat diminta klarifikasi, tuliskan kembali kasus beserta detailnya tanpa data pribadi.
- Admin memilih Login Admin. Pada akses pertama server localhost, tetapkan password sendiri (10–128 karakter, username `admin`). Login berikutnya menggunakan password tersebut; dapat diubah lewat Dashboard. Password disimpan sebagai hash PBKDF2-HMAC-SHA256 dengan salt acak, bukan teks biasa.
- Menu admin: Dashboard, Riwayat Komplain, AI Assistant, Knowledge Base, Model Evaluation dan About Project. Pengujian model kuantitatif tetap Tahap 8.
- SQLite `data/private/portal.sqlite3` terpisah dari dataset, diabaikan oleh Git. Metadata, sumber dan feedback disimpan untuk admin. Teks input bebas dan jawaban hanya disimpan bila pelanggan memilih opsi penyimpanan; contoh sintetis dicatat sebagai contoh. Riwayat sesi pelanggan tidak dipulihkan setelah keluar/new chat.
- Jangan memasukkan data pelanggan sungguhan. Perlindungan pola angka/email tidak mendeteksi semua data pribadi. Prototipe hanya untuk localhost; belum siap untuk akses publik atau operasional perusahaan. Konfigurasikan autentikasi produksi, HTTPS, pembatasan akses dan kebijakan retensi sebelum deployment.
- Pengujian regresi: `python -m pytest tests/test_ui.py -q`. Pengujian memakai database temporer dan mock Gemini, sehingga tidak mencampur riwayat nyata dengan data pengujian.


## Penyempurnaan Tahap 7 — Tiket komplain simulasi

1. Masuk sebagai pelanggan tanpa akun; pilih contoh atau tulis keluhan bebas. Jika AI meminta klarifikasi, detail berikutnya digabung dengan kasus sebelumnya secara terbatas.
2. Setelah kategori komplain teridentifikasi dan draf respons tersedia, isi formulir **Ajukan tiket komplain** dengan resi simulasi format `SIM-000001` (SIM- diikuti enam angka), detail kendala, lalu setujui penyimpanan teks dan kirim. Resi simulasi tidak dikirim ke Gemini.
3. Simpan nomor tiket `CMP-...` dan kode akses rahasia yang muncul sekali. Menu **Pantau tiket** memerlukan keduanya; kode disimpan dalam bentuk hash SHA-256 dari token acak berentropi tinggi. Jangan membagikan kode. Tidak ada akun pelanggan.
4. Admin login seperti sebelumnya, buka **Tiket Komplain**, pilih tiket, klik **Analisis dengan AI Assistant**. Analisis menggunakan pipeline RAG yang sama, tanpa resi dan kode akses. Periksa rekomendasi, simpan draf atau kirim respons dengan status Dalam penanganan, Menunggu informasi, atau Selesai. Draf tidak ditampilkan pada pelanggan.
5. Pelanggan dapat membaca respons CS dan menambahkan informasi melalui Pantau tiket. Informasi tambahan mengembalikan status ke Menunggu CS; tiket Selesai dikunci.

Tabel complaint_tickets dan ticket_events ditambahkan pada database lokal `data/private/portal.sqlite3` secara non-destruktif. Akun admin, riwayat lama, dataset, model dan CSS asli tidak diubah. Gunakan data simulasi saja; aplikasi tidak mengecek resi asli atau terhubung ke sistem JNE. Kode akses yang hilang tidak dapat dipulihkan oleh aplikasi. Pengujian UI dengan database temporer: `python -m pytest tests/test_ui.py -q`.

## Tahap 8 — Evaluasi model

Aktifkan virtual environment dari root proyek. Evaluasi menggunakan 25 query pada
`data/evaluation/test_dataset.csv` yang sudah ada, tanpa memasukkan query evaluasi
ke indeks retrieval dan tanpa mengubah API key, model, dataset, atau UI.

    python -m pytest tests/test_evaluate.py -q
    python -u -m src.evaluate --mode both

Mode `rag` menjalankan fungsi `src.rag_pipeline.ask` yang digunakan chatbot:
klasifikasi, retrieval konteks kategori, generasi dan validasi sumber. Mode
`baseline` menggunakan prompt klasifikasi serta model dan konfigurasi Gemini
yang sama, dengan evidence kosong. Baseline hanya membandingkan klasifikasi,
bukan kualitas draf atau waktu pemrosesan yang identik.

Setiap kasus dicatat langsung. Jika API mengalami gangguan, evaluasi dijeda
dan kasus yang telah selesai tidak diulang. Lanjutkan setelah koneksi/layanan
pulih:

    python -u -m src.evaluate --mode both --retry-errors

Untuk membuat ulang ringkasan tanpa panggilan API:

    python -m src.evaluate --mode summary

Keluaran di `data/evaluation/`:
- `rag_checkpoint.csv`: hasil progres RAG, termasuk kode kesalahan layanan.
- `evaluation_results.csv`: hasil RAG setelah seluruh skenario selesai
  (otomatis dibaca halaman Model Evaluation).
- `baseline_results.csv`: hasil klasifikasi Gemini tanpa retrieval, terpisah
  agar akurasi RAG pada UI tidak tercampur.
- `rag_classification_report.csv`, `baseline_classification_report.csv`:
  precision, recall, F1-score, support per kategori.
- `rag_confusion_matrix.csv`, `baseline_confusion_matrix.csv`: matriks
  label acuan versus prediksi.
- `evaluation_summary.json`: cakupan, akurasi, macro P/R/F1, waktu respons,
  validitas sumber, hit retrieval, ketepatan template dan perilaku respons.

Hit retrieval berarti setidaknya satu dokumen yang diharapkan ditemukan.
Pemeriksaan perilaku memvalidasi kategori, intent, keberadaan draf, sumber
yang sesuai kategori, atau ketiadaan draf untuk klarifikasi dan OOD.
Token F1 hanya mengukur kemiripan kata, bukan evaluasi semantik atau validasi
kualitas oleh petugas. Kesalahan layanan dicatat sebagai ERROR, bukan respons
AI. Jangan menggunakan ringkasan parsial sebagai hasil akhir. Evaluasi ini
eksploratif dengan dataset sintetis kecil; tidak membuktikan kesiapan layanan
operasional. Penilaian kualitas respons secara substantif perlu review tersendiri.

### Evaluasi retrieval tanpa API

    python -u -m src.evaluate_retrieval

Keluaran `retrieval_evaluation.csv` dan `retrieval_summary.json` mengukur
15 kasus in-domain: kategori dokumen top-1, hit@5, precision@5,
serta keberhasilan pemilihan template saat kategori acuan diberikan.
Tahap kedua ini adalah evaluasi komponen dengan kategori diketahui (oracle),
bukan klasifikasi end-to-end. Skenario OOD/ambigu tidak dinilai dengan
retrieval saja karena tidak ada threshold penolakan terkalibrasi.


## Deployment Streamlit Community Cloud

Untuk konfigurasi secrets, akun admin, database dan pembentukan indeks otomatis, lihat [panduan deployment](docs/cloud_deploy.md). Gunakan branch `cloud-deploy` dan entrypoint `cloud_app.py`.
