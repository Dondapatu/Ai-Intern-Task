"""Similarity retriever for OpsFlo Task 4 (RAG Assistant).

Retrieves Top-K chunks from ChromaDB along with cosine similarity scores
and flags whether the best match crosses the minimum relevance threshold.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from embeddings import LocalEmbedder, get_embedder
from vector_store import VECTOR_DB_DIR, get_collection

DEFAULT_TOP_K = 3
DEFAULT_MIN_SIMILARITY = 0.35


def retrieve_relevant_chunks(
    query: str,
    top_k: int = DEFAULT_TOP_K,
    min_similarity: float = DEFAULT_MIN_SIMILARITY,
    persist_dir: Path = VECTOR_DB_DIR,
    embedder: LocalEmbedder | None = None,
) -> dict[str, Any]:
    """Embed a user query and fetch the Top-K most similar document chunks."""
    if not query or not query.strip():
        return {"ok": False, "error": "Query cannot be empty.", "chunks": []}

    collection = get_collection(persist_dir=persist_dir, reset=False)
    total = collection.count()
    if total == 0:
        return {
            "ok": False,
            "error": "Vector database is empty. Run ingestion first: python main.py --ingest",
            "chunks": [],
        }

    active_embedder = embedder or get_embedder()
    query_vec = active_embedder.embed_query(query.strip())

    k = max(1, min(int(top_k), total))
    raw = collection.query(
        query_embeddings=[query_vec],
        n_results=k,
        include=["documents", "metadatas", "distances"],
    )

    ids = (raw.get("ids") or [[]])[0]
    docs = (raw.get("documents") or [[]])[0]
    metas = (raw.get("metadatas") or [[]])[0]
    distances = (raw.get("distances") or [[]])[0]

    chunks: list[dict[str, Any]] = []
    for rank, (cid, text, meta, dist) in enumerate(zip(ids, docs, metas, distances), start=1):
        similarity = round(max(0.0, min(1.0, 1.0 - float(dist))), 4)
        chunks.append(
            {
                "rank": rank,
                "chunk_id": cid,
                "source": (meta or {}).get("source", "unknown"),
                "doc_type": (meta or {}).get("doc_type", "unknown"),
                "similarity_score": similarity,
                "cosine_distance": round(float(dist), 4),
                "above_threshold": similarity >= min_similarity,
                "text": text,
            }
        )

    best_score = chunks[0]["similarity_score"] if chunks else 0.0
    return {
        "ok": True,
        "query": query.strip(),
        "top_k": k,
        "min_similarity": min_similarity,
        "best_similarity": best_score,
        "has_relevant_context": best_score >= min_similarity,
        "embedding_provider": active_embedder.provider_name,
        "embedding_model": active_embedder.model_name,
        "chunks": chunks,
    }
