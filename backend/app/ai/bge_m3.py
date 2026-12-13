"""BGE-M3 embeddings, run locally (spec §16 n° 3).

MIT licence, multilingual (Arabic included), 1024 dimensions. The model (~2.3 GB) is
downloaded once into the Hugging Face cache, then loaded once per worker process.
Course text never leaves the server for this step.
"""

from functools import lru_cache

from app.ai.base import EmbeddingProvider


@lru_cache(maxsize=1)
def _model(name: str):
    from sentence_transformers import SentenceTransformer  # heavy import: only when used

    return SentenceTransformer(name, device="cpu")


class BgeM3EmbeddingProvider(EmbeddingProvider):
    name = "bge-m3"
    dimension = 1024

    def __init__(self, model_name: str = "BAAI/bge-m3", batch_size: int = 8) -> None:
        self.model = model_name
        self.batch_size = batch_size

    def embed(self, texts: list[str]) -> list[list[float]]:
        vectors = _model(self.model).encode(
            texts,
            batch_size=self.batch_size,
            normalize_embeddings=True,  # cosine distance = 1 - dot product
            convert_to_numpy=True,
            show_progress_bar=False,
        )
        return [v.tolist() for v in vectors]
