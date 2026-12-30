"""Semantic search awal. Belum mengklaim akurasi kategori ataupun threshold."""
from src.config import (TOP_K_CATEGORY, TOP_K_TEMPLATE, TOP_K_GUIDE,
                        TOP_K_DEFINITION, COMPLAINT_CATEGORIES)
from src.embeddings import get_embeddings
from src.vector_db import get_collection


def search_category_evidence(query, limit=TOP_K_CATEGORY):
    query = query.strip()
    if not query:
        raise ValueError("Query tidak boleh kosong")
    collection = get_collection()
    if collection.count() == 0:
        raise RuntimeError("Indeks masih kosong. Jalankan python -m src.vector_db.")
    results = collection.query(
        query_embeddings=[get_embeddings().embed_query(query)],
        n_results=min(limit, collection.count()),
        where={"document_type": {"$in": ["definition", "case_example"]}},
        include=["documents", "metadatas", "distances"],
    )
    found = []
    for doc_id, document, metadata, distance in zip(
        results["ids"][0], results["documents"][0],
        results["metadatas"][0], results["distances"][0]
    ):
        found.append({
            "id": doc_id, "content": document,
            "category_id": metadata["category_id"],
            "category_name": metadata["category_name"],
            "distance": float(distance),
        })
    return found


def retrieve_category_context(query, category):
    """Tahap 2: pilih template secara semantik, lalu ambil definisi dan panduan."""
    if category not in COMPLAINT_CATEGORIES:
        raise ValueError("Kategori di luar cakupan.")
    collection = get_collection()
    vector = get_embeddings().embed_query(query)
    documents = []
    for kind, limit in (
        ("response_template", TOP_K_TEMPLATE),
        ("definition", TOP_K_DEFINITION),
        ("information_guide", TOP_K_GUIDE),
    ):
        result = collection.query(
            query_embeddings=[vector],
            n_results=limit,
            where={"$and": [
                {"category_id": {"$eq": category}},
                {"document_type": {"$eq": kind}},
            ]},
            include=["documents", "metadatas", "distances"],
        )
        for doc_id, content, meta, distance in zip(
            result["ids"][0], result["documents"][0],
            result["metadatas"][0], result["distances"][0],
        ):
            documents.append({"id": doc_id, "content": content,
                              "category_id": meta["category_id"],
                              "document_type": meta["document_type"],
                              "distance": float(distance)})
        if not result["ids"][0]:
            raise RuntimeError(f"Dokumen {kind} tidak tersedia untuk {category}.")
    return documents


def demo():
    samples = [
        "Pengiriman sudah melewati estimasi, paket belum sampai.",
        "Status delivered tetapi barang tidak saya terima.",
        "Barang sampai dalam keadaan pecah.",
    ]
    for query in samples:
        print(f"\nQUERY: {query}")
        for hit in search_category_evidence(query, 3):
            print(f"  {hit['id']} | {hit['category_id']} | distance={hit['distance']:.4f}")


if __name__ == "__main__":
    demo()
