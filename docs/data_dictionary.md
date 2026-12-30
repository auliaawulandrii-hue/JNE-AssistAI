# Data Dictionary - JNE Assist AI

## Informasi Dataset

Seluruh data merupakan data sintetis untuk proyek UAS
Kecerdasan Buatan, bukan data atau template resmi JNE.

Dataset belum divalidasi oleh petugas Customer Service.
Tidak menggunakan data pribadi pelanggan.

## Knowledge Base

Lokasi: data/raw/knowledge_base.csv
Jumlah: 51 entri

| Kolom | Keterangan |
|---|---|
| id | Identitas unik dokumen |
| category_id | Kode jenis komplain |
| category_name | Nama jenis komplain |
| document_type | Jenis dokumen |
| content | Isi dokumen |
| source | Sumber data |
| validation_status | Status validasi |

## Jenis Dokumen

- definition: 3 data
- case_example: 30 data
- response_template: 15 data
- information_guide: 3 data

## Kategori Komplain

- C01: Keterlambatan Pengiriman
- C02: Delivered Belum Diterima
- C03: Kerusakan Barang

## Dataset Pengujian

Lokasi: data/evaluation/test_dataset.csv
Jumlah: 25 skenario

| Kolom | Keterangan |
|---|---|
| test_id | Identitas pengujian |
| query | Pertanyaan pengujian |
| scenario_type | Jenis skenario |
| expected_category | Kategori atau tindakan yang diharapkan |
| expected_response | Contoh jawaban referensi |
| expected_source | Kumpulan sumber relevan yang dapat digunakan |
| expected_behavior | Perilaku yang diharapkan |
| source | Sumber data |

## Skenario Pengujian

- In-domain: 15 skenario
- Out-of-domain: 5 skenario
- Ambiguous: 5 skenario

## Ketentuan Evaluasi

Expected response merupakan contoh jawaban acuan.
Jawaban tidak harus sama persis selama maknanya sesuai.

Expected source merupakan kumpulan sumber yang dapat
digunakan, bukan kewajiban mengambil semua dokumen.

Dataset pengujian tidak dimasukkan ke vector database.

## Privasi dan Batasan

Chatbot tidak melakukan tracking paket secara langsung.
Chatbot tidak memproses data pribadi pelanggan.
Respons harus diperiksa petugas sebelum digunakan.
