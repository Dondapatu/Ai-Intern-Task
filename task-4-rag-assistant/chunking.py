"""Document chunking module using LangChain RecursiveCharacterTextSplitter.

Default parameters:
- chunk_size=700 characters: large enough to keep a whole numbered section
  (e.g. all five pre-repair safety steps) in one chunk, small enough for
  precise Top-K retrieval.
- chunk_overlap=50 characters: preserves context across chunk boundaries so
  sentences or numbered steps aren't severed cleanly from their topic.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from langchain_text_splitters import RecursiveCharacterTextSplitter

from document_loader import LoadedDocument

DEFAULT_CHUNK_SIZE = 700
DEFAULT_CHUNK_OVERLAP = 50


@dataclass
class DocumentChunk:
    chunk_id: str
    text: str
    metadata: dict[str, Any]


def chunk_documents(
    documents: list[LoadedDocument],
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    chunk_overlap: int = DEFAULT_CHUNK_OVERLAP,
) -> list[DocumentChunk]:
    """Split loaded documents into overlapping chunks while preserving metadata."""
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
        separators=["\n\n", "\n", ". ", " ", ""],
    )

    chunks: list[DocumentChunk] = []
    for doc in documents:
        source = doc.metadata.get("source", "unknown")
        split_texts = splitter.split_text(doc.content)
        for idx, text in enumerate(split_texts, start=1):
            chunk_id = f"{source}::chunk_{idx:03d}"
            meta = dict(doc.metadata)
            meta["chunk_index"] = idx
            meta["total_doc_chunks"] = len(split_texts)
            meta["chunk_size_setting"] = chunk_size
            meta["chunk_overlap_setting"] = chunk_overlap
            chunks.append(DocumentChunk(chunk_id=chunk_id, text=text.strip(), metadata=meta))
    return chunks
