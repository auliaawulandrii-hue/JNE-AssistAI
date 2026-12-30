"""Validasi dan normalisasi ringan KB sintetis tanpa mengubah data asli."""
import csv
import re
from collections import Counter

from src.config import (
    COMPLAINT_CATEGORIES,
    KNOWLEDGE_BASE_PATH,
    PROCESSED_DATA_PATH,
    TEST_DATASET_PATH,
)

FIELDS = [
    "id", "category_id", "category_name", "document_type",
    "content", "source", "validation_status",
]
TYPES = {"definition", "case_example", "response_template", "information_guide"}
EXPECTED_TYPE_COUNTS = {
    "definition": 3,
    "case_example": 30,
    "response_template": 15,
    "information_guide": 3,
}


def load_csv(path):
    if not path.exists():
        raise FileNotFoundError(f"File tidak ditemukan: {path}")
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            raise ValueError(f"CSV kosong: {path}")
        return reader.fieldnames, list(reader)


def clean_text(value):
    # Pertahankan negasi 'tidak', 'belum' dan tanda baca bermakna.
    return re.sub(r"\s+", " ", (value or "").strip())


def validate_and_clean(rows, fieldnames):
    if fieldnames != FIELDS:
        raise ValueError(f"Header KB tidak sesuai. Diharapkan {FIELDS}, ditemukan {fieldnames}")
    cleaned, ids = [], set()
    for line, row in enumerate(rows, start=2):
        item = {field: clean_text(row.get(field)) for field in FIELDS}
        if any(not value for value in item.values()):
            raise ValueError(f"Baris {line}: terdapat kolom kosong")
        if item["id"] in ids:
            raise ValueError(f"Baris {line}: ID duplikat {item['id']}")
        ids.add(item["id"])
        category = item["category_id"]
        if category not in COMPLAINT_CATEGORIES:
            raise ValueError(f"Baris {line}: kategori tidak valid {category}")
        if item["category_name"] != COMPLAINT_CATEGORIES[category]:
            raise ValueError(f"Baris {line}: nama kategori tidak konsisten")
        if item["document_type"] not in TYPES:
            raise ValueError(f"Baris {line}: tipe dokumen tidak valid")
        cleaned.append(item)
    return cleaned


def process_knowledge_base():
    columns, rows = load_csv(KNOWLEDGE_BASE_PATH)
    cleaned = validate_and_clean(rows, columns)
    if len(cleaned) != 51:
        raise ValueError(f"Jumlah KB seharusnya 51, ditemukan {len(cleaned)}")
    counts = Counter(item["document_type"] for item in cleaned)
    if dict(counts) != EXPECTED_TYPE_COUNTS:
        raise ValueError(f"Distribusi tipe dokumen tidak sesuai: {dict(counts)}")
    per_category = Counter(item["category_id"] for item in cleaned)
    if any(per_category.get(category) != 17 for category in COMPLAINT_CATEGORIES):
        raise ValueError(f"Distribusi kategori seharusnya 17/kategori: {dict(per_category)}")
    test_columns, test_rows = load_csv(TEST_DATASET_PATH)
    if "query" not in test_columns or len(test_rows) != 25:
        raise ValueError("Dataset evaluasi harus berisi 25 query.")
    test_queries = {clean_text(row.get("query")).casefold() for row in test_rows}
    kb_contents = {row["content"].casefold() for row in cleaned}
    if test_queries & kb_contents:
        raise ValueError("Terdapat query evaluasi yang identik dengan konten KB.")
    PROCESSED_DATA_PATH.parent.mkdir(parents=True, exist_ok=True)
    with PROCESSED_DATA_PATH.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(cleaned)
    print(f"PREPROCESSING BERHASIL: {len(cleaned)} dokumen")
    print(f"Distribusi: {dict(sorted(counts.items()))}")
    print(f"Per kategori: {dict(sorted(per_category.items()))}")
    print(f"Output: {PROCESSED_DATA_PATH}")
    return cleaned


if __name__ == "__main__":
    process_knowledge_base()
