"""OpsFlo Task 4 — Retrieval-Based AI Assistant (RAG) CLI.

Examples:
    python main.py --ingest
    python main.py --ask "What should I do if the conveyor belt starts vibrating?"
    python main.py --ask "Who invented the telephone?"
    python main.py --retrieve-only "How do I safely repair hydraulic oil seepage?"
    python main.py
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

TASK_DIR = Path(__file__).resolve().parent
LOG_FILE = TASK_DIR / "logs" / "retrieval_logs.json"

if str(TASK_DIR) not in sys.path:
    sys.path.insert(0, str(TASK_DIR))

from chunking import DEFAULT_CHUNK_OVERLAP, DEFAULT_CHUNK_SIZE  # noqa: E402
from llm_handler import generate_grounded_answer, get_llm_status  # noqa: E402
from retriever import DEFAULT_MIN_SIMILARITY, DEFAULT_TOP_K, retrieve_relevant_chunks  # noqa: E402
from vector_store import get_store_stats, ingest_documents  # noqa: E402


def _append_log(entry: dict[str, Any]) -> None:
    """Persist retrieval trace (query, chunks, sources, scores, answer) as JSON."""
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    records: list[dict[str, Any]] = []
    if LOG_FILE.exists():
        try:
            records = json.loads(LOG_FILE.read_text(encoding="utf-8"))
            if not isinstance(records, list):
                records = []
        except json.JSONDecodeError:
            records = []
    records.append(entry)
    LOG_FILE.write_text(json.dumps(records, indent=2), encoding="utf-8")


def answer_question(
    query: str,
    top_k: int = DEFAULT_TOP_K,
    min_similarity: float = DEFAULT_MIN_SIMILARITY,
    retrieve_only: bool = False,
) -> dict[str, Any]:
    """Run full RAG pipeline: retrieve chunks -> generate grounded answer -> log."""
    retrieval = retrieve_relevant_chunks(
        query=query,
        top_k=top_k,
        min_similarity=min_similarity,
    )
    if not retrieval.get("ok"):
        return retrieval

    if retrieve_only:
        generation = {
            "ok": True,
            "grounded": True,
            "refused": not retrieval["has_relevant_context"],
            "provider": "retrieve-only",
            "model": None,
            "answer": None,
        }
    else:
        generation = generate_grounded_answer(
            query=query,
            chunks=retrieval["chunks"],
            has_relevant_context=retrieval["has_relevant_context"],
        )

    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "query": retrieval["query"],
        "top_k": retrieval["top_k"],
        "min_similarity": retrieval["min_similarity"],
        "best_similarity": retrieval["best_similarity"],
        "has_relevant_context": retrieval["has_relevant_context"],
        "embedding_provider": retrieval["embedding_provider"],
        "embedding_model": retrieval["embedding_model"],
        "retrieved_chunks": retrieval["chunks"],
        "generation": generation,
    }
    _append_log(record)
    return {"ok": True, **record}


def _display_result(result: dict[str, Any]) -> None:
    if not result.get("ok"):
        print(f"Error: {result.get('error')}")
        return

    print(f"\nUser Question: {result['query']}")
    print(f"Best Similarity: {result['best_similarity']} (threshold: {result['min_similarity']})")
    print("\nRetrieved Chunks:")
    for chunk in result["retrieved_chunks"]:
        flag = "RELEVANT" if chunk["above_threshold"] else "LOW"
        print(f"  [{chunk['rank']}] {chunk['source']} | score={chunk['similarity_score']} [{flag}]")
        snippet = chunk["text"].replace("\n", " ")
        print(f"      {snippet[:220]}{'...' if len(snippet) > 220 else ''}")

    gen = result["generation"]
    if gen.get("answer"):
        print(f"\nGenerated Answer ({gen['provider']}):")
        print(f"  {gen['answer']}\n")


def main() -> None:
    parser = argparse.ArgumentParser(description="OpsFlo Task 4 — Maintenance RAG Assistant")
    parser.add_argument("--ingest", action="store_true", help="Chunk, embed, and store documents into ChromaDB")
    parser.add_argument("--chunk-size", type=int, default=DEFAULT_CHUNK_SIZE, help="Chunk size in characters")
    parser.add_argument("--chunk-overlap", type=int, default=DEFAULT_CHUNK_OVERLAP, help="Chunk overlap in characters")
    parser.add_argument("--ask", metavar="QUESTION", help="Ask a question using RAG")
    parser.add_argument("--retrieve-only", metavar="QUESTION", help="Inspect retrieved chunks without LLM call")
    parser.add_argument("--top-k", type=int, default=DEFAULT_TOP_K, help="Number of chunks to retrieve")
    parser.add_argument("--min-similarity", type=float, default=DEFAULT_MIN_SIMILARITY, help="Minimum cosine similarity")
    parser.add_argument("--stats", action="store_true", help="Show ChromaDB index statistics")
    args = parser.parse_args()

    if args.ingest:
        summary = ingest_documents(chunk_size=args.chunk_size, chunk_overlap=args.chunk_overlap)
        print(json.dumps(summary, indent=2))
        return

    if args.stats:
        print(json.dumps(get_store_stats(), indent=2))
        return

    if args.retrieve_only:
        res = answer_question(args.retrieve_only, top_k=args.top_k, min_similarity=args.min_similarity, retrieve_only=True)
        _display_result(res)
        return

    if args.ask:
        res = answer_question(args.ask, top_k=args.top_k, min_similarity=args.min_similarity)
        _display_result(res)
        return

    print("OpsFlo Task 4 — Maintenance RAG Assistant (type 'exit' to quit)")
    print(f"Index stats: {get_store_stats()}")
    print(f"LLM status: {get_llm_status()['message']}\n")
    while True:
        try:
            q = input("Question > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nExiting.")
            break
        if not q:
            continue
        if q.lower() in {"exit", "quit"}:
            break
        _display_result(answer_question(q, top_k=args.top_k, min_similarity=args.min_similarity))


if __name__ == "__main__":
    main()
