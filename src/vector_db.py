"""Indeks Chroma persistent khusus knowledge base sintetis."""
import csv
import chromadb
from langchain_chroma import Chroma

from src.config import (
    COLLECTION_NAME, DISTANCE_METRIC, EMBEDDING_DIMENSION,
    PROCESSED_DATA_PATH, VECTOR_STORE_DIR,
)
from src.embeddings import get_embeddings
from src.preprocessing import process_knowledge_base


def get_collection():
    VECTOR_STORE_DIR.mkdir(parents=True, exist_ok=True)
    client = chromadb.PersistentClient(path=str(VECTOR_STORE_DIR))
    return client.get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": DISTANCE_METRIC},
    )


def build_index(rows=None):
    # Data raw tidak disentuh. Hanya ID milik KB proyek yang dikelola.
    if rows is None:
        rows = process_knowledge_base()
    embeddings = get_embeddings()
    vectors = embeddings.embed_documents([row["content"] for row in rows])
    if len(vectors) != len(rows):
        raise RuntimeError("Jumlah vektor tidak cocok dengan jumlah dokumen.")
    if any(len(vector) != EMBEDDING_DIMENSION for vector in vectors):
        raise RuntimeError("Dimensi embedding tidak sesuai konfigurasi.")
    collection = get_collection()
    ids = [row["id"] for row in rows]
    metadata = [{field: row[field] for field in row if field != "content"} for row in rows]
    collection.upsert(
        ids=ids,
        documents=[row["content"] for row in rows],
        embeddings=vectors,
        metadatas=metadata,
    )
    # Jika data lama dari proses pengindeksan sebelumnya dihapus dari CSV,
    # singkirkan ID itu juga, tanpa menyentuh koleksi lain.
    stale_ids = set(collection.get(include=[])["ids"]) - set(ids)
    if stale_ids:
        collection.delete(ids=sorted(stale_ids))
    print(f"CHROMADB BERHASIL: {collection.count()} dokumen di {COLLECTION_NAME}")
    if collection.count() != len(rows):
        raise RuntimeError("Jumlah data indeks tidak sesuai dengan knowledge base.")
    return collection


def get_vector_store():
    return Chroma(
        client=chromadb.PersistentClient(path=str(VECTOR_STORE_DIR)),
        collection_name=COLLECTION_NAME,
        embedding_function=get_embeddings(),
        collection_metadata={"hnsw:space": DISTANCE_METRIC},
    )


if __name__ == "__main__":
    build_index()
