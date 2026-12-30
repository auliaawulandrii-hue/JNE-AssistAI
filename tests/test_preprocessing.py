"""Pengujian data dan normalisasi tanpa koneksi jaringan."""
import csv
from pathlib import Path
from src.config import PROCESSED_DATA_PATH, KNOWLEDGE_BASE_PATH, TEST_DATASET_PATH
from src.preprocessing import process_knowledge_base, clean_text


def test_preprocessing_integrity():
    rows = process_knowledge_base()
    assert len(rows) == 51
    assert len({r["id"] for r in rows}) == 51
    assert PROCESSED_DATA_PATH.exists()
    with TEST_DATASET_PATH.open(encoding="utf-8-sig", newline="") as handle:
        assert len(list(csv.DictReader(handle))) == 25


def test_negation_preserved():
    assert clean_text("  belum    diterima ") == "belum diterima"
    assert clean_text("tidak  ada paket") == "tidak ada paket"
