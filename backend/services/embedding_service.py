"""Lazy-loaded sentence-transformer embeddings."""
import os
from functools import lru_cache


@lru_cache(maxsize=1)
def get_model():
    from sentence_transformers import SentenceTransformer
    model_name = os.getenv('EMBEDDING_MODEL', 'all-MiniLM-L6-v2')
    return SentenceTransformer(model_name)


def generate_embedding(text: str) -> list[float]:
    value = (text or '').strip()
    embedding = get_model().encode(value, normalize_embeddings=True)
    return embedding.tolist()


def generate_embeddings(texts: list[str]) -> list[list[float]]:
    clean_texts = [str(text or '') for text in texts]
    if not clean_texts:
        return []
    embeddings = get_model().encode(
        clean_texts,
        normalize_embeddings=True,
        show_progress_bar=False,
        batch_size=32,
    )
    return embeddings.tolist()
