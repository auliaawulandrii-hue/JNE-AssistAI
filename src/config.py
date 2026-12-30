"""Konfigurasi terpusat proyek. Tidak menyimpan atau menampilkan API key."""
import os
import tempfile
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
EVALUATION_DIR = DATA_DIR / "evaluation"
VECTOR_STORE_DIR = (Path(tempfile.gettempdir()) / "jne-assist-cloud" / "vector_store"
                    if os.getenv("JNE_CLOUD_MODE") == "1" else BASE_DIR / "vector_store")

KNOWLEDGE_BASE_PATH = RAW_DIR / "knowledge_base.csv"
PROCESSED_DATA_PATH = PROCESSED_DIR / "knowledge_base_clean.csv"
TEST_DATASET_PATH = EVALUATION_DIR / "test_dataset.csv"
EVALUATION_RESULTS_PATH = EVALUATION_DIR / "evaluation_results.csv"

load_dotenv(BASE_DIR / ".env")
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")

EMBEDDING_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
EMBEDDING_DIMENSION = 384
COLLECTION_NAME = "jne_knowledge_base"
DISTANCE_METRIC = "cosine"
TOP_K_CATEGORY = 5
TOP_K_TEMPLATE = 2
TOP_K_GUIDE = 1
TOP_K_DEFINITION = 1
TEMPERATURE = 0.2
MAX_OUTPUT_TOKENS = 1024
COMPLAINT_CATEGORIES = {
    "C01": "Keterlambatan Pengiriman",
    "C02": "Delivered Belum Diterima",
    "C03": "Kerusakan Barang",
}
APP_NAME = "JNE Assist AI"
APP_VERSION = "1.0.0"
DISCLAIMER = "Prototipe akademik; bukan aplikasi resmi JNE. Respons harus ditinjau petugas."
