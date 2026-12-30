# Panduan pengguna JNE Assist AI

Website: https://jne-assist-ai.streamlit.app/

Aplikasi proyek UAS Kecerdasan Buatan untuk penanganan komplain pengiriman berbantuan RAG. Tidak terhubung ke tracking resmi JNE. Gunakan referensi dan keluhan contoh, bukan nomor resi atau data pribadi nyata.

## A. Pelanggan (tanpa akun)

1. Buka website dan tekan **Masuk sebagai Pelanggan**.
2. Ketik keluhan atau tekan **Coba contoh** pada kategori yang relevan: Keterlambatan, Delivered belum diterima, Kerusakan barang.
3. Baca respons awal chatbot. Jika diminta klarifikasi, tulis detail kendala tambahan (tanpa data pribadi). Beri feedback bila diperlukan.
4. Jika tersedia formulir **Lanjutkan ke Customer Service**, isi nomor referensi dengan format SIM- diikuti enam digit (misalnya SIM-123456). Ini referensi internal, bukan resi asli. Isi detail kendala dan centang persetujuan penyimpanan, lalu tekan **Kirim Komplain**.
5. Simpan nomor tiket CMP dan kode akses yang muncul. Kode akses bersifat rahasia dan tidak dapat dipulihkan dari hash.
6. Tekan **Pantau tiket**, isi nomor tiket dan kode akses, lalu pilih **Lihat status**. Jika kode salah, aplikasi menolak akses.
7. Baca pesan petugas. Bila diminta atau ada perkembangan, tulis **Informasi tambahan untuk CS** dan kirim. Status kembali Menunggu CS.
8. Jika masalah telah teratasi, berikan konfirmasi yang jelas; misalnya “Paket sudah saya terima” untuk keterlambatan. Khusus kerusakan, konfirmasikan bahwa masalah kerusakannya sudah terselesaikan, bukan sekadar paket tiba.
9. Tunggu respons akhir CS. Status Selesai berarti tiket sudah ditutup; riwayat dapat dilihat tetapi informasi tambahan tidak dapat dikirim lagi.

Riwayat percakapan chatbot hanya selama sesi. Riwayat tiket dapat diakses lagi dengan nomor dan kode akses. Jangan membagikan kode tersebut.

## B. Admin / Customer Service

1. Dari landing page pilih **Login Admin**. Masukkan username admin dan password yang telah ditetapkan secara privat.
2. Buka **Dashboard** untuk melihat ringkasan respons dan distribusi kategori.
3. Pilih **Tiket Komplain**, gunakan filter status dan pilih tiket yang hendak ditangani.
4. Tekan **Analisis dengan AI Assistant**. Baca kategori, rekomendasi status, alasan, dan sumber. Jika terdapat riwayat, AI mempertimbangkan perkembangan terakhir.
5. Periksa draf respons. Jangan menyatakan telah melakukan pelacakan/pemeriksaan/kompensasi bila belum ada bukti. Perbaiki respons jika diperlukan.
6. **Simpan draf** untuk pekerjaan internal. Draf belum dikirim dan status belum berubah.
7. Pilih status **Dalam penanganan**, **Menunggu informasi**, atau **Selesai**, lalu tekan **Kirim respons**. Hanya tindakan ini mengubah status dan mengirim pesan.
8. Bila pelanggan memberi informasi tambahan, kembali ke daftar tiket, buka tiket tersebut, atau tekan **Analisis ulang dengan RAG**. Tinjau hasil sebelum mengirim.
9. Tutup tiket setelah ada konfirmasi penyelesaian yang cukup. Rekomendasi AI bukan keputusan otomatis.
10. Halaman **Riwayat Komplain** menampilkan catatan chatbot; **Knowledge Base** memuat 51 dokumen dan filter; **Model Evaluation** menampilkan hasil evaluasi tersimpan; **AI Assistant** umum dapat digunakan untuk menyusun first response tanpa membuka tiket.
11. Keluar melalui **Keluar / pilih akses**. Password dapat diubah melalui Dashboard oleh admin; jangan bagikan kredensial.

| Status | Makna |
|---|---|
| Menunggu CS | Tiket baru atau pelanggan mengirim informasi tambahan |
| Dalam penanganan | CS sudah menanggapi tetapi masalah belum selesai |
| Menunggu informasi | CS meminta detail tambahan |
| Selesai | CS menutup tiket; riwayat dapat ditinjau |

## C. Skenario demonstrasi UAS

Gunakan satu kasus sintetis kategori C01. Pelanggan membuka chatbot, mengisi keluhan, membuat tiket dengan referensi SIM, admin memilih tiket dan meminta konfirmasi penerimaan menggunakan draf AI, pelanggan memberi konfirmasi, admin menjalankan analisis ulang dan menerima rekomendasi Selesai, kemudian admin menutup secara manual. Buka kembali tiket dari sisi pelanggan untuk melihat status akhir.

Tunjukkan kategori, sumber retrieval, dan alasan rekomendasi dalam panel hasil admin. Jelaskan bahwa model tidak melacak paket dan tidak mengubah status sendiri. Untuk kategori C03, penerimaan saja tidak cukup sebagai bukti penyelesaian.

## D. Masalah umum

| Kondisi | Tindakan |
|---|---|
| Chatbot lambat pada akses pertama | Tunggu inisialisasi embedding/index, lalu coba kembali |
| Gagal menghasilkan respons | Periksa jaringan, batas penggunaan Gemini, atau indeks; jika tetap gagal, laporkan kepada pengelola |
| Konfigurasi layanan belum siap | Pengelola memeriksa kode diagnostik dan Streamlit Secrets secara privat |
| Nomor tiket / kode akses tidak sesuai | Periksa kembali nomor dan kode dari bukti pengajuan |
| Tidak dapat menambah informasi | Periksa status tiket; tiket Selesai terkunci |
| Rekomendasi AI kurang sesuai | Admin dapat analisis ulang atau edit respons sendiri; sumber dan riwayat perlu diperiksa |

Untuk instalasi lokal dan konfigurasi cloud, baca README dan panduan deployment di repository. Jangan mengubah atau membagikan API key, password, kode akses, atau DSN PostgreSQL.
