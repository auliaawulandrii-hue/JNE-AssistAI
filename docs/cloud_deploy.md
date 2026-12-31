# Deployment JNE Assist AI — Streamlit Community Cloud

Branch: `cloud-deploy`. Main file: `cloud_app.py`. Python 3.11.
Versi localhost tetap di branch `main` dan memakai `app.py`.

1. Masuk ke https://share.streamlit.io/ dengan akun yang memiliki akses repository.
2. Buat app dari repository `auliaawulandrii-hue/JNE-AssistAI`, branch `cloud-deploy`, main file `cloud_app.py`.
3. Advanced settings: pilih Python 3.11. Isi Secrets secara privat (bukan di GitHub):

```toml
GOOGLE_API_KEY = "ISI_API_KEY_GEMINI_YANG_SUDAH_DIMILIKI"
GEMINI_MODEL = "gemini-3.5-flash-lite"
JNE_ADMIN_PASSWORD = "GANTI_DENGAN_PASSWORD_BARU_KUAT_MINIMAL_16_KARAKTER"
JNE_STORAGE_MODE = "postgres"
JNE_DATABASE_URL = "postgresql://USER:PASSWORD@HOST:5432/DATABASE?sslmode=require"
```

Gunakan database PostgreSQL terpisah dengan TLS dan hak akses terbatas. Database laptop tidak disalin.
Username admin adalah admin; password diinisialisasi sekali, disimpan sebagai hash PBKDF2 dengan salt.
Perubahan password melalui UI tidak ditimpa oleh secret jika admin sudah ada.
Jangan menaruh secret atau database nyata di repo / chat.

Untuk penilaian UAS tanpa database eksternal: gunakan `JNE_STORAGE_MODE = "sqlite_demo"` dan hapus baris JNE_DATABASE_URL.
Tiket disimpan pada filesystem sementara server, sehingga dapat hilang setelah restart/redeploy.
Jangan gunakan data pelanggan nyata. Batasi akses aplikasi pada peserta demo/penilai jika memungkinkan; bukan kanal resmi JNE.

4. Deploy. Pada panggilan AI pertama model embedding diunduh dan indeks 51 dokumen dibuat otomatis dari CSV yang sudah diproses. Waktu awal bisa lebih lama. Indeks dipakai kembali pada proses berikutnya.
5. Uji pelanggan: tiga kategori komplain, respons awal, buat tiket referensi SIM-000001, simpan nomor tiket dan kode akses, cek status.
6. Uji admin: login, riwayat, AI Assistant, draf, balasan dan perubahan status.
7. Uji pelanggan: lihat balasan, informasi tambahan, hingga tiket selesai.
8. Uji restart hanya untuk database PostgreSQL: tiket dan admin harus tetap ada. Untuk mode demo, jangan mengandalkan persistensi.
9. Jika deployment gagal, cek log dependensi, kapasitas RAM/CPU, koneksi Hugging Face, kuota Gemini dan database. Jangan bagikan log yang mengandung kredensial.

Catatan: alur tiket tidak terintegrasi dengan sistem tracking JNE. Pengujian online dilakukan setelah deployment aktual dan secret valid tersedia.
