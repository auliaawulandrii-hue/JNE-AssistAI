import csv
from pathlib import Path

# ==================================================
# 1. KONFIGURASI FOLDER
# ==================================================

BASE_DIR = Path(__file__).resolve().parent

RAW_DIR = BASE_DIR / "data" / "raw"
PROCESSED_DIR = BASE_DIR / "data" / "processed"
EVALUATION_DIR = BASE_DIR / "data" / "evaluation"
DOCS_DIR = BASE_DIR / "docs"

for folder in [
    RAW_DIR,
    PROCESSED_DIR,
    EVALUATION_DIR,
    DOCS_DIR,
    BASE_DIR / "vector_store",
    BASE_DIR / "src",
    BASE_DIR / "tests"
]:
    folder.mkdir(parents=True, exist_ok=True)


# ==================================================
# 2. DEFINISI JENIS KOMPLAIN
# ==================================================

categories = {
    "C01": {
        "name": "Keterlambatan Pengiriman",
        "definition": (
            "Paket belum diterima pelanggan meskipun "
            "telah melewati estimasi waktu pengiriman."
        ),
        "guide": (
            "Informasi awal: nomor resi dan estimasi pengiriman. "
            "Tujuan: pengecekan keterlambatan pengiriman. "
            "Larangan: menjamin tanggal kedatangan paket "
            "tanpa informasi yang terverifikasi."
        )
    },
    "C02": {
        "name": "Delivered Belum Diterima",
        "definition": (
            "Status pengiriman menunjukkan paket telah diterima, "
            "tetapi pelanggan menyatakan belum menerima paket."
        ),
        "guide": (
            "Informasi awal: nomor resi dan status penerimaan. "
            "Tujuan: pengecekan informasi penerimaan paket. "
            "Larangan: menyatakan paket hilang tanpa bukti."
        )
    },
    "C03": {
        "name": "Kerusakan Barang",
        "definition": (
            "Paket telah diterima pelanggan, tetapi barang "
            "atau kemasan mengalami kerusakan."
        ),
        "guide": (
            "Informasi awal: nomor resi, kondisi barang, "
            "dan kondisi kemasan. "
            "Tujuan: pengecekan kerusakan barang. "
            "Larangan: menjanjikan kompensasi atau "
            "penggantian barang tanpa dasar."
        )
    }
}


# ==================================================
# 3. CONTOH KASUS KOMPLAIN
# ==================================================

cases = {
    "C01": [
        "Paket saya sudah melewati estimasi tapi belum sampai.",
        "Sudah seminggu paket saya belum datang, padahal estimasinya tiga hari.",
        "Kenapa pengiriman saya lama sekali dan sudah lewat jadwal?",
        "Paket saya belum bergerak sejak beberapa hari dan sudah melewati estimasi.",
        "Estimasi pengiriman kemarin, tapi sampai sekarang belum diterima.",
        "Barang saya seharusnya tiba hari Senin, sekarang belum sampai.",
        "Paketnya kok belum datang padahal sudah lewat estimasi?",
        "Pengiriman sudah melebihi waktu yang dijanjikan.",
        "Sudah lewat batas estimasi, bagaimana status paket saya?",
        "Paket saya terlambat dari jadwal pengiriman."
    ],
    "C02": [
        "Status paket sudah delivered, tetapi saya belum menerima paketnya.",
        "Di tracking tertulis paket diterima, padahal barang belum sampai.",
        "Paket dinyatakan terkirim tetapi tidak ada yang menerima di rumah.",
        "Kenapa statusnya selesai padahal paket belum saya terima?",
        "Di aplikasi sudah delivered, tapi paketnya tidak ada.",
        "Saya belum menerima barang meskipun status pengiriman sudah selesai.",
        "Status paket sudah diterima, tetapi saya tidak tahu siapa penerimanya.",
        "Paket tercatat sudah sampai, namun tidak ada di alamat saya.",
        "Barang belum saya terima, tetapi tracking menunjukkan sudah terkirim.",
        "Sistem menyatakan paket diterima, tetapi saya tidak memegang paket tersebut."
    ],
    "C03": [
        "Paket sudah sampai tetapi barang di dalamnya rusak.",
        "Barang yang saya terima dalam kondisi pecah.",
        "Kemasan paket penyok dan barang di dalamnya ikut rusak.",
        "Paket datang dengan kondisi basah dan barang mengalami kerusakan.",
        "Barang yang dikirim mengalami kerusakan saat saya terima.",
        "Saya menerima paket dengan kemasan sobek dan isi rusak.",
        "Produk di dalam paket patah ketika saya buka.",
        "Paket sampai dalam kondisi tidak utuh.",
        "Barang elektronik yang saya terima mengalami kerusakan fisik.",
        "Paket sudah diterima tetapi kondisi barangnya tidak baik."
    ]
}


# ==================================================
# 4. TEMPLATE FIRST RESPONSE
# ==================================================

templates = {
    "C01": [
        "Mohon maaf atas keterlambatan pengiriman paket Bapak/Ibu. Mohon kesediaannya memberikan nomor resi agar kami dapat membantu melakukan pengecekan lebih lanjut.",

        "Kami memahami ketidaknyamanan Bapak/Ibu karena paket belum diterima sesuai estimasi. Mohon informasikan nomor resi untuk pengecekan status pengiriman.",

        "Mohon maaf paket Bapak/Ibu belum tiba sesuai estimasi. Kami memerlukan nomor resi dan informasi estimasi pengiriman untuk membantu pengecekan.",

        "Terima kasih telah menyampaikan kendala pengiriman. Mohon maaf atas keterlambatan yang terjadi. Mohon informasikan nomor resi paket Bapak/Ibu.",

        "Kami memahami kekhawatiran Bapak/Ibu terkait keterlambatan paket. Mohon kesediaannya memberikan nomor resi agar kendala tersebut dapat diperiksa lebih lanjut."
    ],
    "C02": [
        "Mohon maaf atas kendala paket yang berstatus telah diterima. Mohon informasikan nomor resi agar kami dapat membantu melakukan pengecekan informasi penerimaan paket.",

        "Kami memahami ketidaknyamanan Bapak/Ibu karena paket belum diterima meskipun status pengiriman telah selesai. Mohon kesediaannya memberikan nomor resi untuk pengecekan.",

        "Mohon maaf atas ketidaksesuaian status pengiriman yang Bapak/Ibu alami. Mohon informasikan nomor resi dan status penerimaan yang tertera pada pelacakan.",

        "Terima kasih telah menyampaikan kendala tersebut. Mohon maaf paket belum diterima meskipun berstatus delivered. Mohon berikan nomor resi untuk pengecekan lebih lanjut.",

        "Kami memahami kekhawatiran Bapak/Ibu terkait paket yang tercatat telah diterima. Mohon kesediaannya memberikan nomor resi agar informasi penerimaan dapat diperiksa."
    ],
    "C03": [
        "Mohon maaf atas ketidaknyamanan terkait kondisi barang yang diterima. Mohon informasikan nomor resi dan kondisi kerusakan barang untuk pengecekan lebih lanjut.",

        "Kami memahami kendala Bapak/Ibu terkait barang yang diterima dalam kondisi rusak. Mohon kesediaannya memberikan nomor resi serta keterangan kerusakan.",

        "Mohon maaf atas kondisi paket yang tidak sesuai harapan. Mohon informasikan nomor resi dan kondisi barang serta kemasan saat diterima.",

        "Terima kasih telah menyampaikan kendala tersebut. Kami mohon maaf atas kerusakan barang yang dialami. Mohon berikan nomor resi dan informasi mengenai kerusakan barang.",

        "Kami memahami ketidaknyamanan Bapak/Ibu terkait kerusakan paket. Mohon kesediaannya memberikan nomor resi serta keterangan kondisi paket agar dapat dilakukan pengecekan lebih lanjut."
    ]
}


# ==================================================
# 5. MEMBENTUK KNOWLEDGE BASE
# ==================================================

knowledge_base = []


def add_document(doc_id, category_id, document_type, content):
    knowledge_base.append({
        "id": doc_id,
        "category_id": category_id,
        "category_name": categories[category_id]["name"],
        "document_type": document_type,
        "content": content,
        "source": "Synthetic UAS",
        "validation_status": "Draft"
    })


# Definisi: 3 data
for i, (code, category) in enumerate(categories.items(), 1):
    add_document(
        f"DEF-{i:03d}",
        code,
        "definition",
        category["definition"]
    )


# Contoh kasus: 30 data
counter = 1

for code, items in cases.items():
    for content in items:
        add_document(
            f"CASE-{counter:03d}",
            code,
            "case_example",
            content
        )
        counter += 1


# Template respons: 15 data
counter = 1

for code, items in templates.items():
    for content in items:
        add_document(
            f"RESP-{counter:03d}",
            code,
            "response_template",
            content
        )
        counter += 1


# Panduan informasi: 3 data
for i, (code, category) in enumerate(categories.items(), 1):
    add_document(
        f"GUIDE-{i:03d}",
        code,
        "information_guide",
        category["guide"]
    )


# ==================================================
# 6. SIMPAN KNOWLEDGE BASE
# ==================================================

kb_columns = [
    "id",
    "category_id",
    "category_name",
    "document_type",
    "content",
    "source",
    "validation_status"
]

kb_path = RAW_DIR / "knowledge_base.csv"

with open(kb_path, "w", newline="", encoding="utf-8-sig") as file:
    writer = csv.DictWriter(file, fieldnames=kb_columns)
    writer.writeheader()
    writer.writerows(knowledge_base)


# ==================================================
# 7. DATASET PENGUJIAN
# ==================================================

test_queries = [
    # C01 - Keterlambatan
    ("Paket seharusnya tiba dua hari lalu, tetapi belum datang.", "C01"),
    ("Barang belum sampai walaupun estimasi pengirimannya sudah habis.", "C01"),
    ("Kiriman saya molor dari perkiraan waktu tiba.", "C01"),
    ("Sudah lewat jadwal kedatangan, paket masih dalam perjalanan.", "C01"),
    ("Estimasi maksimal tiga hari, sekarang sudah hari keenam.", "C01"),

    # C02 - Delivered belum diterima
    ("Tracking menunjukkan paket diterima, tapi saya tidak mendapatkannya.", "C02"),
    ("Status pengiriman selesai, padahal tidak ada paket di rumah.", "C02"),
    ("Paket katanya sudah diserahkan, tetapi saya belum menerimanya.", "C02"),
    ("Di pelacakan tertulis delivered, barangnya tidak ada.", "C02"),
    ("Penerimaan paket sudah tercatat, tetapi keluarga saya tidak menerimanya.", "C02"),

    # C03 - Kerusakan barang
    ("Saat dibuka ternyata isi paket sudah retak.", "C03"),
    ("Barang tiba dengan kondisi hancur di dalam kardus.", "C03"),
    ("Kemasan paket rusak dan produknya ikut penyok.", "C03"),
    ("Barang yang baru diterima ternyata patah.", "C03"),
    ("Paket terkena air sehingga isinya mengalami kerusakan.", "C03"),

    # Out-of-domain
    ("Berapa tarif pengiriman ke Surabaya?", "OOD"),
    ("Bagaimana cara melamar kerja di JNE?", "OOD"),
    ("Di mana lokasi kantor cabang terdekat?", "OOD"),
    ("Bagaimana cara menjadi agen JNE?", "OOD"),
    ("Apakah ada promo ongkos kirim bulan ini?", "OOD"),

    # Ambigu / perlu klarifikasi
    ("Paket saya bermasalah.", "CLARIFY"),
    ("Saya kecewa dengan pengiriman ini.", "CLARIFY"),
    ("Tolong bantu cek barang saya.", "CLARIFY"),
    ("Paket saya belum datang.", "CLARIFY"),
    ("Ada masalah dengan status paket saya.", "CLARIFY")
]


expected_sources = {
    "C01": "DEF-001|GUIDE-001|RESP-001|RESP-002|RESP-003|RESP-004|RESP-005",
    "C02": "DEF-002|GUIDE-002|RESP-006|RESP-007|RESP-008|RESP-009|RESP-010",
    "C03": "DEF-003|GUIDE-003|RESP-011|RESP-012|RESP-013|RESP-014|RESP-015",
    "OOD": "",
    "CLARIFY": ""
}

expected_responses = {
    "C01": templates["C01"][0],
    "C02": templates["C02"][0],
    "C03": templates["C03"][0],
    "OOD": (
        "Mohon maaf, pertanyaan tersebut berada di luar "
        "ruang lingkup chatbot penanganan komplain pengiriman."
    ),
    "CLARIFY": (
        "Mohon informasikan lebih lanjut mengenai kendala "
        "paket yang dialami agar jenis komplain dapat ditentukan."
    )
}

expected_behaviors = {
    "C01": "Identifikasi kategori dan rekomendasi first response.",
    "C02": "Identifikasi kategori dan rekomendasi first response.",
    "C03": "Identifikasi kategori dan rekomendasi first response.",
    "OOD": "Menolak pertanyaan di luar ruang lingkup secara sopan.",
    "CLARIFY": "Meminta klarifikasi sebelum menentukan kategori."
}

test_dataset = []

for i, (query, category) in enumerate(test_queries, 1):

    if category == "OOD":
        scenario = "out_of_domain"
    elif category == "CLARIFY":
        scenario = "ambiguous"
    else:
        scenario = "in_domain"

    test_dataset.append({
        "test_id": f"T{i:02d}",
        "query": query,
        "scenario_type": scenario,
        "expected_category": category,
        "expected_response": expected_responses[category],
        "expected_source": expected_sources[category],
        "expected_behavior": expected_behaviors[category],
        "source": "Synthetic UAS"
    })


# ==================================================
# 8. SIMPAN DATASET PENGUJIAN
# ==================================================

test_path = EVALUATION_DIR / "test_dataset.csv"

test_columns = [
    "test_id",
    "query",
    "scenario_type",
    "expected_category",
    "expected_response",
    "expected_source",
    "expected_behavior",
    "source"
]

with open(test_path, "w", newline="", encoding="utf-8-sig") as file:
    writer = csv.DictWriter(file, fieldnames=test_columns)
    writer.writeheader()
    writer.writerows(test_dataset)


# ==================================================
# 9. DATA DICTIONARY
# ==================================================

dictionary = """# Data Dictionary - JNE Assist AI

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
"""

dictionary_path = DOCS_DIR / "data_dictionary.md"

dictionary_path.write_text(dictionary, encoding="utf-8")


# ==================================================
# 10. VALIDASI DATASET
# ==================================================

assert len(knowledge_base) == 51
assert len(test_dataset) == 25

assert len({
    row["id"] for row in knowledge_base
}) == 51

assert len({
    row["test_id"] for row in test_dataset
}) == 25

kb_contents = {
    row["content"].strip().lower()
    for row in knowledge_base
}

assert not any(
    row["query"].strip().lower() in kb_contents
    for row in test_dataset
)

print("=" * 50)
print("JNE ASSIST AI - DATASET GENERATOR")
print("=" * 50)
print("Knowledge Base : 51 entri")
print("Dataset Uji    : 25 skenario")
print("Total Data     : 76 entri")
print("Validasi ID    : Berhasil")
print("Validasi duplikat persis KB dan query uji: Berhasil")
print("-" * 50)
print(f"Knowledge Base : {kb_path}")
print(f"Dataset Uji    : {test_path}")
print(f"Dokumentasi    : {dictionary_path}")
print("=" * 50)
print("DATASET BERHASIL DIBUAT")
