"""Unit tests for Task 4 document loading, chunking, and threshold logic."""

from __future__ import annotations

import sys
from pathlib import Path

TASK_DIR = Path(__file__).resolve().parent.parent
if str(TASK_DIR) not in sys.path:
    sys.path.insert(0, str(TASK_DIR))

from chunking import chunk_documents  # noqa: E402
from document_loader import load_documents  # noqa: E402
from llm_handler import REFUSAL_MESSAGE, generate_grounded_answer  # noqa: E402


def test_load_documents_reads_all_four_topics() -> None:
    docs = load_documents()
    sources = {d.metadata["source"] for d in docs}
    assert len(docs) >= 4
    assert "maintenance_manual.txt" in sources
    assert "machine_safety.txt" in sources
    assert "troubleshooting.txt" in sources
    assert "preventive_schedule.txt" in sources


def test_chunk_documents_preserves_metadata_and_bounds() -> None:
    docs = load_documents()
    chunks = chunk_documents(docs, chunk_size=500, chunk_overlap=50)
    assert len(chunks) > len(docs)
    for chunk in chunks:
        assert chunk.chunk_id
        assert chunk.metadata["source"]
        assert chunk.metadata["doc_type"]
        assert len(chunk.text) <= 550


def test_refusal_when_no_relevant_context() -> None:
    result = generate_grounded_answer(
        query="Who invented the telephone?",
        chunks=[],
        has_relevant_context=False,
    )
    assert result["ok"] is True
    assert result["refused"] is True
    assert result["answer"] == REFUSAL_MESSAGE
