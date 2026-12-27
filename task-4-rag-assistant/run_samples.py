"""Run Task 4 sample questions (in-domain + out-of-domain) and save outputs."""

from __future__ import annotations

import json
import sys
from pathlib import Path

TASK_DIR = Path(__file__).resolve().parent
if str(TASK_DIR) not in sys.path:
    sys.path.insert(0, str(TASK_DIR))

from main import answer_question  # noqa: E402
from vector_store import get_store_stats, ingest_documents  # noqa: E402


def main() -> None:
    inputs_path = TASK_DIR / "sample_inputs" / "test_questions.json"
    output_path = TASK_DIR / "sample_outputs" / "rag_sample_outputs.json"
    output_path.parent.mkdir(parents=True, exist_ok=True)

    stats = get_store_stats()
    if not stats.get("indexed"):
        ingest_summary = ingest_documents()
    else:
        ingest_summary = stats

    data = json.loads(inputs_path.read_text(encoding="utf-8"))
    results: dict[str, list[dict]] = {"in_domain_questions": [], "out_of_domain_questions": []}

    for group in ("in_domain_questions", "out_of_domain_questions"):
        for question in data[group]:
            res = answer_question(query=question, top_k=3, min_similarity=0.35)
            results[group].append(res)

    payload = {"index_summary": ingest_summary, "results": results}
    output_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    total = len(results["in_domain_questions"]) + len(results["out_of_domain_questions"])
    print(f"Saved {total} RAG sample outputs to {output_path}")


if __name__ == "__main__":
    main()
