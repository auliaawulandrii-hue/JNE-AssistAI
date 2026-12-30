"""Adapter Gemini dengan konfigurasi .env yang sudah tersedia."""
import json
from functools import lru_cache
from google import genai
from google.genai import types
from src.config import GOOGLE_API_KEY, GEMINI_MODEL, TEMPERATURE, MAX_OUTPUT_TOKENS


@lru_cache(maxsize=1)
def get_client():
    if not GOOGLE_API_KEY:
        raise RuntimeError("GOOGLE_API_KEY belum dikonfigurasi.")
    return genai.Client(api_key=GOOGLE_API_KEY)


def generate_json(instruction, payload):
    response = get_client().models.generate_content(
        model=GEMINI_MODEL,
        contents=json.dumps(payload, ensure_ascii=False),
        config=types.GenerateContentConfig(
            system_instruction=instruction,
            temperature=TEMPERATURE,
            max_output_tokens=MAX_OUTPUT_TOKENS,
            response_mime_type="application/json",
        ),
    )
    if not response.text:
        raise RuntimeError("Gemini tidak mengembalikan teks.")
    content = response.text.strip()
    if content.startswith("```"):
        content = content.split("\n", 1)[-1].rsplit("```", 1)[0].strip()
    try:
        result = json.loads(content)
    except json.JSONDecodeError as exc:
        raise RuntimeError("Format jawaban Gemini tidak valid.") from exc
    if not isinstance(result, dict):
        raise RuntimeError("Format jawaban Gemini harus berupa objek.")
    return result
