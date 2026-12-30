"""Tes integrasi Gemini dengan data sintetis baru, bukan dataset evaluasi."""
from src.rag_pipeline import ask, print_result

SAMPLES = [
    ("Buatkan respons untuk paket yang belum tiba setelah batas estimasi.", "C01"),
    ("Sistem mencatat paket sudah diserahkan, tetapi penerima belum menerima barangnya.", "C02"),
    ("Pelanggan melapor kaca dalam paket pecah saat diterima. Buatkan draf respons.", "C03"),
    ("Paket saya ada kendala.", "CLARIFY"),
    ("Berapa biaya kirim satu kilogram?", "OOD"),
    ("Apa pengertian kategori kerusakan barang?", "C03"),
]

def main():
    passed = 0
    for query, expected in SAMPLES:
        print("\nINPUT:", query, flush=True)
        try:
            answer = ask(query)
            print_result(answer)
            if query.startswith("Apa pengertian"):
                ok = (answer["category"] == expected and answer["intent"] == "information"
                      and bool(answer["explanation"] and answer["source_ids"]))
            else:
                ok = answer["category"] == expected and (
                    bool(answer["first_response"] and answer["source_ids"])
                    if expected.startswith("C0") else not answer["first_response"])
            passed += int(ok)
            print("SMOKE:", "PASS" if ok else "FAIL", flush=True)
        except Exception as exc:
            print("SMOKE ERROR:", type(exc).__name__, str(exc)[:300], flush=True)
    print(f"SMOKE: {passed}/{len(SAMPLES)} lolos", flush=True)
    if passed != len(SAMPLES):
        raise SystemExit(1)

if __name__ == "__main__":
    main()
