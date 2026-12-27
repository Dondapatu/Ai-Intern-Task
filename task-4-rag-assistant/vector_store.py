"""Persistent ChromaDB vector store for OpsFlo Task 4 (RAG Assistant).

Stores document chunk texts, their dense embeddings, and source metadata
using cosine similarity (hnsw:space = cosine) so scores are intuitive:
    similarity = 1.0 - cosine_distance
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import chromadb

from chunking import DEFAULT_CHUNK_OVERLAP, DEFAULT_CHUNK_SIZE, DocumentChunk, chunk_documents
from document_loader import DOCUMENTS_DIR, load_documents
from embeddings import LocalEmbedder, get_embedder

VECTOR_DB_DIR = Path(__file__).resolve().parent / "vector_db"
COLLECTION_NAME = "maintenance_documents"


def get_collection(
    persist_dir: Path = VECTOR_DB_DIR,
    collection_name: str = COLLECTION_NAME,
    reset: bool = False,
):
    """Open (or recreate) the persistent ChromaDB collection."""
    persist_dir.mkdir(parents=True, exist_ok=True)
    client = chromadb.PersistentClient(path=str(persist_dir))
    if reset:
        try:
            client.delete_collection(name=collection_name)
        except Exception:
            pass
    return client.get_or_create_collection(
        name=collection_name,
        metadata={"hnsw:space": "cosine"},
    )


def ingest_documents(
    documents_dir: Path = DOCUMENTS_DIR,
    persist_dir: Path = VECTOR_DB_DIR,
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    chunk_overlap: int = DEFAULT_CHUNK_OVERLAP,
    embedder: LocalEmbedder | None = None,
    reset: bool = True,
) -> dict[str, Any]:
    """Load, chunk, embed, and store all maintenance documents in ChromaDB."""
    docs = load_documents(documents_dir)
    if not docs:
        raise ValueError(f"No readable documents found in {documents_dir}")

    chunks: list[DocumentChunk] = chunk_documents(
        docs,
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
    )

    active_embedder = embedder or get_embedder()
    texts = [c.text for c in chunks]
    embeddings = active_embedder.embed_documents(texts)

    collection = get_collection(persist_dir=persist_dir, reset=reset)
    collection.upsert(
        ids=[c.chunk_id for c in chunks],
        documents=texts,
        embeddings=embeddings,
        metadatas=[c.metadata for c in chunks],
    )

    return {
        "ok": True,
        "documents_loaded": len(docs),
        "chunks_indexed": len(chunks),
        "chunk_size": chunk_size,
        "chunk_overlap": chunk_overlap,
        "embedding_provider": active_embedder.provider_name,
        "embedding_model": active_embedder.model_name,
        "collection_name": COLLECTION_NAME,
        "persist_dir": str(persist_dir),
        "sources": [d.metadata["source"] for d in docs],
    }


def get_store_stats(persist_dir: Path = VECTOR_DB_DIR) -> dict[str, Any]:
    """Return summary stats about the current persistent ChromaDB collection."""
    if not persist_dir.exists():
        return {"indexed": False, "chunk_count": 0, "sources": []}
    try:
        collection = get_collection(persist_dir=persist_dir, reset=False)
        count = collection.count()
        if count == 0:
            return {"indexed": False, "chunk_count": 0, "sources": []}
        sample = collection.get(include=["metadatas"])
        sources = sorted({m.get("source", "unknown") for m in (sample.get("metadatas") or [])})
        return {
            "indexed": True,
            "collection_name": COLLECTION_NAME,
            "chunk_count": count,
            "sources": sources,
        }
    except Exception as exc:
        return {"indexed": False, "chunk_count": 0, "sources": [], "error": str(exc)}
