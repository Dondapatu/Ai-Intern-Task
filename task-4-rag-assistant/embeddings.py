"""Embedding generator for OpsFlo Task 4 (RAG Assistant).

Supports:
- local  : sentence-transformers (default: all-MiniLM-L6-v2, no API key needed)
- openai : OpenAI text-embedding-3-small (via httpx REST API)
- gemini : Google text-embedding-004 (via httpx REST API)

The exact same embedding model is used for both document ingestion and user queries.
"""

from __future__ import annotations

import os
from abc import ABC, abstractmethod
from pathlib import Path

import httpx
from dotenv import load_dotenv

TASK_DIR = Path(__file__).resolve().parent
ROOT_DIR = TASK_DIR.parent

load_dotenv(TASK_DIR / ".env", override=False)
load_dotenv(ROOT_DIR / ".env", override=False)


class BaseEmbedder(ABC):
    provider_name: str
    model_name: str

    @abstractmethod
    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """Embed a batch of document chunk strings."""

    @abstractmethod
    def embed_query(self, query: str) -> list[float]:
        """Embed a single user query string."""


class LocalSentenceTransformerEmbedder(BaseEmbedder):
    def __init__(self, model_name: str) -> None:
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


class OpenAIEmbedder(BaseEmbedder):
    def __init__(self, api_key: str, model_name: str = "text-embedding-3-small") -> None:
        self.provider_name = "openai"
        self.model_name = model_name
        self._api_key = api_key

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        resp = httpx.post(
            "https://api.openai.com/v1/embeddings",
            headers={"Authorization": f"Bearer {self._api_key}", "Content-Type": "application/json"},
            json={"model": self.model_name, "input": texts},
            timeout=60.0,
        )
        if resp.status_code >= 400:
            raise RuntimeError(f"OpenAI embedding error ({resp.status_code}): {resp.text[:300]}")
        data = sorted(resp.json()["data"], key=lambda item: item["index"])
        return [item["embedding"] for item in data]

    def embed_query(self, query: str) -> list[float]:
        return self.embed_documents([query])[0]


class GeminiEmbedder(BaseEmbedder):
    def __init__(self, api_key: str, model_name: str = "text-embedding-004") -> None:
        self.provider_name = "gemini"
        self.model_name = model_name
        self._api_key = api_key

    def _embed_single(self, text: str) -> list[float]:
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.model_name}:embedContent?key={self._api_key}"
        )
        resp = httpx.post(url, json={"content": {"parts": [{"text": text}]}}, timeout=30.0)
        if resp.status_code >= 400:
            raise RuntimeError(f"Gemini embedding error ({resp.status_code}): {resp.text[:300]}")
        return resp.json()["embedding"]["values"]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._embed_single(t) for t in texts]

    def embed_query(self, query: str) -> list[float]:
        return self._embed_single(query)


_CACHED_EMBEDDER: BaseEmbedder | None = None


def get_embedder() -> BaseEmbedder:
    """Instantiate and cache the configured embedding model."""
    global _CACHED_EMBEDDER
    if _CACHED_EMBEDDER is not None:
        return _CACHED_EMBEDDER

    provider = os.getenv("EMBEDDING_PROVIDER", "local").strip().lower()
    if provider == "openai":
        key = os.getenv("OPENAI_API_KEY", "").strip()
        if not key:
            raise RuntimeError("EMBEDDING_PROVIDER=openai requires OPENAI_API_KEY in .env.")
        _CACHED_EMBEDDER = OpenAIEmbedder(key, os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small"))
    elif provider == "gemini":
        key = os.getenv("GEMINI_API_KEY", "").strip()
        if not key:
            raise RuntimeError("EMBEDDING_PROVIDER=gemini requires GEMINI_API_KEY in .env.")
        _CACHED_EMBEDDER = GeminiEmbedder(key, os.getenv("GEMINI_EMBEDDING_MODEL", "text-embedding-004"))
    else:
        model_name = os.getenv("LOCAL_EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2").strip()
        _CACHED_EMBEDDER = LocalSentenceTransformerEmbedder(model_name)

    return _CACHED_EMBEDDER


def get_embedding_info() -> dict[str, str]:
    """Return active embedding provider configuration without loading weights."""
    provider = os.getenv("EMBEDDING_PROVIDER", "local").strip().lower()
    if provider == "openai":
        model = os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small")
    elif provider == "gemini":
        model = os.getenv("GEMINI_EMBEDDING_MODEL", "text-embedding-004")
    else:
        provider = "local"
        model = os.getenv("LOCAL_EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2")
    return {"provider": provider, "model": model}
