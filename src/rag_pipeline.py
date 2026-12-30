"""Retrieval dua tahap, generasi jawaban, dan validasi referensi."""
import re
from time import perf_counter
from src.config import COMPLAINT_CATEGORIES, DISCLAIMER
from src.llm import generate_json
from src.prompts import CATEGORY_PROMPT, ANSWER_PROMPT
from src.retriever import search_category_evidence, retrieve_category_context


def _result(start, **fields):
    return {
        "category": "", "category_name": "", "intent": "",
        "message": "", "explanation": "", "information_needed": [],
        "first_response": "", "source_ids": [], "sources": [],
        "retrieved_ids": [], "disclaimer": DISCLAIMER,
        **fields, "response_time": round(perf_counter() - start, 3),
    }


def ask(query):
    start = perf_counter()
    query = query.strip()
    if not query:
        return _result(start, category="CLARIFY", message="Masukkan kasus atau pertanyaan komplain.")
    # Perlindungan awal, bukan deteksi PII yang sempurna.
    if re.search(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}|\d(?:[\d .-]*\d){7,}", query):
        return _result(start, category="CLARIFY",
                       message="Hapus nomor resi, telepon, email, dan data pribadi sebelum mencoba kembali.")
    if len(query) > 3000:
        return _result(start, category="CLARIFY", message="Ringkas komplain hingga 3000 karakter.")
    evidence = search_category_evidence(query)
    decision = generate_json(CATEGORY_PROMPT, {"query": query, "evidence": evidence})
    category = decision.get("category")
    intent = decision.get("intent")
    if category not in {*COMPLAINT_CATEGORIES, "CLARIFY", "OOD"}:
        raise RuntimeError("Kategori dari Gemini tidak valid.")
    if intent not in {"information", "response"}:
        raise RuntimeError("Intent dari Gemini tidak valid.")
    if category in {"CLARIFY", "OOD"}:
        # Jangan mengirim draf respons bila klasifikasi belum jelas.
        fallback = ("Mohon jelaskan kendala lebih spesifik." if category == "CLARIFY"
                    else "Pertanyaan di luar cakupan tiga jenis komplain.")
        message = decision.get("message")
        return _result(start, category=category, intent=intent,
                       message=message if isinstance(message, str) and message.strip() else fallback,
                       retrieved_ids=[d["id"] for d in evidence])

    context = retrieve_category_context(query, category)
    result = generate_json(ANSWER_PROMPT, {
        "query": query, "category": category, "intent": intent, "context": context,
    })
    by_id = {doc["id"]: doc for doc in context}
    refs = result.get("source_ids")
    if not isinstance(refs, list) or not refs or any(
        not isinstance(ref, str) or ref not in by_id for ref in refs
    ):
        raise RuntimeError("Sumber jawaban tidak dapat diverifikasi dari retrieval.")
    refs = list(dict.fromkeys(refs))
    explanation = result.get("explanation")
    info = result.get("information_needed")
    draft = result.get("first_response")
    if not isinstance(explanation, str) or not explanation.strip():
        raise RuntimeError("Penjelasan kosong atau tidak valid.")
    if not isinstance(info, list) or any(not isinstance(item, str) for item in info):
        raise RuntimeError("Informasi awal tidak valid.")
    if not isinstance(draft, str):
        raise RuntimeError("Format first response tidak valid.")
    if intent == "response" and (not draft.strip() or not any(
        by_id[ref]["document_type"] == "response_template" for ref in refs
    )):
        raise RuntimeError("Draf first response tidak memiliki rujukan template yang valid.")

    # Semua rujukan adalah data sintetis. Jangan tampilkan klaim bahwa
    # dokumen atau template adalah rujukan resmi perusahaan.
    combined = " ".join([explanation, draft, *info])
    if re.search(r"\b(?:templat(?:e)?|SOP|panduan|prosedur|dokumen|data)\s+(?:yang\s+)?resmi\b", combined, re.IGNORECASE):
        raise RuntimeError("Jawaban menyebut referensi resmi. Buat ulang tanpa klaim tersebut.")

    return _result(start, category=category,
                   category_name=COMPLAINT_CATEGORIES[category], intent=intent,
                   explanation=explanation, information_needed=info,
                   first_response=draft, source_ids=refs,
                   sources=[by_id[ref] for ref in refs],
                   retrieved_ids=list(dict.fromkeys(
                       [d["id"] for d in evidence + context])))


def print_result(answer):
    print("Kategori:", answer["category"], answer["category_name"])
    for key in ("message", "explanation", "first_response"):
        if answer[key]:
            print(f"{key.replace('_', ' ').title()}: {answer[key]}")
    if answer["information_needed"]:
        print("Informasi awal:", "; ".join(answer["information_needed"]))
    if answer["sources"]:
        print("Sumber:", ", ".join(answer["source_ids"]))
    print("Waktu respons:", answer["response_time"], "detik")
    print(answer["disclaimer"])


def main():
    print("JNE Assist AI | Prototipe akademik. Ketik exit untuk keluar.")
    print("Gunakan kasus sintetis; jangan masukkan data pelanggan.")
    while True:
        try:
            query = input("\nKomplain: ")
        except (EOFError, KeyboardInterrupt):
            break
        if query.strip().lower() in {"exit", "quit", "keluar"}:
            break
        try:
            print_result(ask(query))
        except Exception as exc:
            print(f"Jawaban belum dapat dihasilkan ({type(exc).__name__}). "
                  "Periksa koneksi, kuota API, dan indeks; coba kembali.")


if __name__ == "__main__":
    main()
