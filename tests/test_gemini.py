import os
from pathlib import Path
from dotenv import load_dotenv
from google import genai

BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env")

api_key = os.getenv("GOOGLE_API_KEY")
model_name = os.getenv("GEMINI_MODEL")

if not api_key:
    raise ValueError("GOOGLE_API_KEY belum dikonfigurasi.")

if not model_name:
    raise ValueError("GEMINI_MODEL belum dikonfigurasi.")

client = genai.Client(api_key=api_key)

try:
    response = client.models.generate_content(
        model=model_name,
        contents=(
            "Perkenalkan dirimu secara singkat dalam "
            "bahasa Indonesia sebagai asisten Customer Service."
        )
    )

    print("=" * 50)
    print("PENGUJIAN GEMINI API")
    print("=" * 50)
    print(f"Model: {model_name}")
    print()
    print(response.text)
    print()
    print("KONEKSI GEMINI BERHASIL")

except Exception as error:
    print("KONEKSI GEMINI GAGAL")
    print(error)
    raise
