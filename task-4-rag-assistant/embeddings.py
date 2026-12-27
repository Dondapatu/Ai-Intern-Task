"""Local embedding generator for OpsFlo Task 4 (RAG Assistant).

Uses sentence-transformers (default: all-MiniLM-L6-v2) for both document
ingestion and user queries so vectors stay in the exact same semantic space
with zero external embedding API costs.
"""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

TASK_DIR = Path(__file__).resolve().parent
ROOT_DIR = TASK_DIR.parent

load_dotenv(TASK_DIR / ".env", override=False)
load_dotenv(ROOT_DIR / ".env", override=False)

DEFAULT_MODEL = "sentence-transformers/all-MiniLM-L6-v2"


class LocalEmbedder:
    """Thin wrapper around SentenceTransformer producing normalized float vectors."""

    def __init__(self, model_name: str = DEFAULT_MODEL) -> None:
        from sentence_transformers import SentenceTransformer

        self.provider_name = "local"
        self.model_name = model_name
        self._model = SentenceTransformer(model_name)

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        vectors = self._model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
        return [vec.tolist() for vec in vectors]

    def embed_query(self, query: str) -> list[float]:
        vec = self._model.encode([query], normalize_embeddings=True, show_progress_bar=False)[0]
        return vec.tolist()


_CACHED_EMBEDDER: LocalEmbedder | None = None


def get_embedder() -> LocalEmbedder:
    """Instantiate and cache the local sentence-transformer model."""
    global _CACHED_EMBEDDER
    if _CACHED_EMBEDDER is None:
        model_name = os.getenv("LOCAL_EMBEDDING_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL
        _CACHED_EMBEDDER = LocalEmbedder(model_name)
    return _CACHED_EMBEDDER


def get_embedding_info() -> dict[str, str]:
    """Return active embedding configuration without loading model weights."""
    model_name = os.getenv("LOCAL_EMBEDDING_MODEL", DEFAULT_MODEL).strip() or DEFAULT_MODEL
    return {"provider": "local", "model": model_name}
