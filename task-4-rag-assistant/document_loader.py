"""Document loader for OpsFlo Task 4 (RAG Assistant).

Reads maintenance documents from documents/ and attaches metadata
(source filename, inferred document type, and full text length).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

DOCUMENTS_DIR = Path(__file__).resolve().parent / "documents"


@dataclass
class LoadedDocument:
    content: str
    metadata: dict[str, Any] = field(default_factory=dict)


def _extract_doc_type(text: str, filename: str) -> str:
    """Read 'Document Type:' header if present, otherwise infer from filename."""
    for line in text.splitlines()[:10]:
        if line.lower().startswith("document type:"):
            return line.split(":", 1)[1].strip()
    stem = Path(filename).stem.lower()
    if "safety" in stem:
        return "Safety Instructions"
    if "trouble" in stem:
        return "Troubleshooting Reference"
    if "schedule" in stem:
        return "Preventive Schedule"
    return "Maintenance Manual"


def load_documents(directory: Path = DOCUMENTS_DIR) -> list[LoadedDocument]:
    """Load all .txt and .md maintenance documents with structured metadata."""
    if not directory.exists():
        raise FileNotFoundError(f"Documents directory not found: {directory}")

    docs: list[LoadedDocument] = []
    files = sorted(
        p for p in directory.iterdir()
        if p.is_file() and p.suffix.lower() in {".txt", ".md"}
    )
    for path in files:
        text = path.read_text(encoding="utf-8").strip()
        if not text:
            continue
        docs.append(
            LoadedDocument(
                content=text,
                metadata={
                    "source": path.name,
                    "doc_type": _extract_doc_type(text, path.name),
                    "source_path": str(path.resolve()),
                    "char_count": len(text),
                },
            )
        )
    return docs
