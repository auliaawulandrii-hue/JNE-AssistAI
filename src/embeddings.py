"""Pembuat embedding multibahasa untuk retrieval lokal."""
from functools import lru_cache
from langchain_huggingface import HuggingFaceEmbeddings
from src.config import EMBEDDING_MODEL


@lru_cache(maxsize=1)
def get_embeddings():
    return HuggingFaceEmbeddings(
        model_name=EMBEDDING_MODEL,
        encode_kwargs={"normalize_embeddings": True},
        query_encode_kwargs={"normalize_embeddings": True},
    )


def smoke_test():
    embeddings = get_embeddings()
    result = embeddings.embed_query("Paket saya belum diterima setelah estimasi.")
    print(f"EMBEDDING BERHASIL: panjang vektor = {len(result)}")
    return result


if __name__ == "__main__":
    smoke_test()
