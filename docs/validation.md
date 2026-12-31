# Dokumentasi pengujian dan evaluasi

Tanggal validasi utama: 30 Desember 2026. Versi pengembangan awal f0816d9 setelah perbaikan tahap 10. Hasil di bawah membedakan evaluasi terdahulu, regresi otomatis, integrasi lokal dengan API nyata, dan bukti penggunaan cloud. Pengujian bukan sertifikasi keamanan atau kesiapan operasional.

## 1. Dataset dan metode

- Knowledge base: 51 entri (3 definisi, 30 contoh, 15 template, 3 panduan), 17 entri per kategori. Data sintetis; belum divalidasi petugas JNE.
- Dataset evaluasi: 25 skenario, 5 masing-masing C01, C02, C03, CLARIFY, OOD. Terpisah dari indeks retrieval.
- Baseline: Gemini dengan prompt klasifikasi yang sama dan evidence kosong. Baseline hanya klasifikasi, bukan generasi draf.
- RAG: klasifikasi dengan evidence, retrieval kategori, generasi respons, dan verifikasi ID sumber.
- Evaluasi retrieval tahap 2 memakai kategori acuan (oracle), bukan klasifikasi end-to-end.

## 2. Hasil evaluasi Tahap 8 (tersimpan di repository)

Sumber: data/evaluation/evaluation_summary.json, retrieval_summary.json dan laporan CSV terkait. Angka ini bukan penghitungan ulang setelah deployment.

| Metrik | Baseline | RAG |
|---|---:|---:|
| Skenario sukses / total | 25/25 | 25/25 |
| Coverage | 100% | 100% |
| Accuracy kategori | 100% | 100% |
| Macro precision | 100% | 100% |
| Macro recall | 100% | 100% |
| Macro F1-score | 100% | 100% |
| Rata-rata waktu respons sukses | 1,561 s | 6,68 s |
| Validitas sitasi | Tidak diukur | 100% |
| Hit retrieval | Tidak diukur | 100% |
| Expected template citation rate | Tidak diukur | 100% |
| Behavior pass rate | Tidak diukur | 100% |
| Rata-rata token F1 terhadap satu acuan | Tidak diukur | 0,3984 |

Baseline dan RAG sama-sama memperoleh akurasi 100% pada 25 skenario: tidak ada bukti peningkatan akurasi klasifikasi dari sampel ini. RAG memberikan manfaat struktural berupa draf dan referensi yang dapat ditelusuri, dengan waktu lebih lama karena pekerjaan tambahan. Waktu baseline tidak setara dengan generasi end-to-end RAG. Token F1 merupakan kemiripan leksikal, bukan penilaian kebenaran makna.

### Hasil retrieval (15 kasus in-domain)

| Metrik | Nilai |
|---|---:|
| Top-1 category accuracy | 100% |
| Category hit@5 | 100% |
| Category precision@5 | 96% |
| Oracle category template hit | 100% |
| Oracle category context precision | 100% |

Precision = TP/(TP+FP); recall = TP/(TP+FN); F1 = 2PR/(P+R); accuracy = jumlah prediksi benar / jumlah skenario. Macro dihitung sebagai rata-rata per label. Hit retrieval berarti minimal satu dokumen yang diharapkan ditemukan. Sitasi valid berarti ID berada pada konteks retrieval, bukan verifikasi fakta oleh manusia. Ukuran sampel kecil dan sintetis; tidak mendukung generalisasi akurasi 100%.

## 3. Regresi otomatis dan API nyata Tahap 10

| Tahap | Hasil |
|---|---|
| Sebelum perbaikan retry (ea67ea9) | 56 tes lulus |
| Setelah perbaikan retry (fb0a08b) | 59 tes lulus termasuk dua tes retrieval nyata |
| Setelah perbaikan penjelasan penutupan (f0816d9) | 31 tes terfokus lulus (subset suite, bukan 31 kasus independen tambahan) |
| Integrasi Gemini nyata lokal | 4 dari 5 first response / klarifikasi / OOD lulus percobaan awal; C01 mengalami 503 dan berhasil pada pengujian ulang |
| Tindak lanjut Gemini nyata | 3 dari 3 sesuai status acuan |

Test retry memastikan 503 dicoba ulang maksimum satu kali di lapisan aplikasi, tidak membuat riwayat ganda, dan 429 tidak diulang. Pada uji ulang C01 menghasilkan tiga sumber (44,47 detik termasuk proses uji; bukan metrik rata-rata Tahap 8). Tindak lanjut: pengantaran ulang → Dalam penanganan; paket diterima → Selesai; kerusakan belum teratasi → Dalam penanganan.

## 4. Validasi black-box

Legenda: cloud = diamati di website online; lokal = integrasi API nyata; otomatis = test dengan database temporer/mock Gemini bila diperlukan.

| ID | Skenario | Bukti / cakupan | Hasil |
|---|---|---|---|
| V01 | Akses tamu | cloud | Lulus |
| V02 | Keluhan C01 | cloud + lokal | Lulus setelah uji ulang |
| V03 | Keluhan C02 | lokal | Lulus |
| V04 | Keluhan C03 | lokal | Lulus |
| V05 | First response | cloud C01 | Lulus |
| V06 | Buat tiket | cloud CMP-000002 | Lulus |
| V07 | Akses tiket benar dan salah | cloud | Lulus |
| V08 | Balasan CS dan informasi tambahan | cloud | Lulus |
| V09 | Status selesai | cloud | Lulus |
| V10 | Login admin | cloud, kredensial diisi secara aman | Lulus |
| V11 | Dashboard & riwayat komplain | cloud | Lulus |
| V12 | Pilih tiket | cloud | Lulus |
| V13 | Analisis RAG admin | cloud | Lulus setelah retry |
| V14 | Respons lanjutan | cloud | Lulus |
| V15 | Rekomendasi status | cloud WORK dan DONE | Lulus |
| V16 | Edit dan simpan draf | cloud | Lulus |
| V17 | Kirim respons | cloud | Lulus |
| V18 | Selesaikan tiket manual | cloud | Lulus |
| V19 | Knowledge Base dan Model Evaluation | cloud 51 dokumen, 25 hasil evaluasi | Lulus |
| V20 | Data cloud terbaca antar-sesi | cloud melalui aplikasi | Lulus; DSN PostgreSQL tidak diperiksa langsung |
| V21 | Data bertahan setelah restart server | Tidak melakukan restart terencana | Belum diuji langsung |
| V22 | Akses sesi browser berbeda | cloud dua sesi, bukan dua perangkat fisik | Lulus dalam cakupan sesi |
| V23 | Pembatasan akses | cloud kode tiket salah ditolak + otomatis role | Lulus dalam cakupan uji |
| V24 | Pemeriksaan kredensial Git | file terlacak dan pola API key yang diperiksa | Lulus pemeriksaan terbatas |
| V25 | Kegagalan Gemini | otomatis 503/429 serta retry admin cloud | Lulus |

### Bukti alur end-to-end

Tiket pengujian CMP-000002 (referensi SIM-906010) ditandai sebagai pengujian; tidak terkait pengiriman nyata. Catatan pengamatan: pelanggan masuk tanpa akun, chatbot memberi first response C01, tiket dibuat dan informasi tambahan tercatat, kode salah ditolak, admin melihat tiket dan menyimpan draf, mengirim respons status Dalam penanganan, sesi pelanggan terpisah membaca balasan, pelanggan mengonfirmasi penerimaan, AI merekomendasikan Selesai dan CS memilih serta mengirim respons penutupan. Pelanggan kemudian melihat status Selesai. Tiket pengujian tidak dihapus; tiket lain tidak diubah. Kode akses tidak dicantumkan dalam dokumentasi.

### Perbaikan dan batas verifikasi

- fb0a08b: Retry recoverable chatbot RAG failures.
- f0816d9: Clarify AI closure is a staff recommendation. AI tidak mengubah status; penjelasan rekomendasi DONE dinormalisasi agar jelas bahwa CS yang menutup. Perbaikan ini diuji otomatis, belum diuji ulang langsung sesudah push.
- Tidak ada koneksi tracking resmi atau pemeriksaan pengiriman nyata. Tidak ada bukti langsung restart cloud, pemeriksaan DSN PostgreSQL, audit keamanan lengkap, atau evaluasi kualitas respons oleh petugas CS. Upaya tersebut di luar cakupan pengujian yang tercatat.

## 5. Reproduksi pengujian

Aktifkan virtual environment dan jalankan dari root repository. Bangun indeks jika belum ada. Suite otomatis tidak membutuhkan kredensial cloud; smoke_rag dan evaluate menggunakan API nyata dan dapat memakai kuota. Jangan menggunakan data pelanggan nyata.

```powershell
python -m src.vector_db
python -m pytest tests/test_preprocessing.py tests/test_retrieval.py tests/test_rag.py tests/test_evaluate.py tests/test_ui.py tests/test_cloud.py tests/test_ticket_analysis.py tests/test_ticket_followup.py -q
python -m tests.smoke_rag
```

Evaluasi yang sudah ada dapat ditinjau tanpa mengganti dataset atau hasil: buka Model Evaluation dan baca file data/evaluation. Perintah untuk membuat ulang ringkasan saja: python -m src.evaluate --mode summary. Jalankan evaluasi penuh hanya bila memang ingin melakukan evaluasi baru dan menggunakan kuota API; jangan menimpa bukti lama tanpa menyimpan versi terpisah.
