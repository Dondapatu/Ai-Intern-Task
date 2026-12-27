"""FastAPI web interface for OpsFlo Task 4 (Retrieval-Based AI Assistant / RAG).

Run:
    uvicorn app:app --reload --port 8004
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

TASK_DIR = Path(__file__).resolve().parent
if str(TASK_DIR) not in sys.path:
    sys.path.insert(0, str(TASK_DIR))

from chunking import DEFAULT_CHUNK_OVERLAP, DEFAULT_CHUNK_SIZE  # noqa: E402
from embeddings import get_embedding_info  # noqa: E402
from llm_handler import get_llm_status  # noqa: E402
from main import LOG_FILE, answer_question  # noqa: E402
from vector_store import get_store_stats, ingest_documents  # noqa: E402

app = FastAPI(title="OpsFlo Task 4 — Maintenance RAG Assistant", version="1.0.0")
app.mount("/static", StaticFiles(directory=str(TASK_DIR / "static")), name="static")


class IngestRequest(BaseModel):
    chunk_size: int = Field(DEFAULT_CHUNK_SIZE, ge=150, le=2000)
    chunk_overlap: int = Field(DEFAULT_CHUNK_OVERLAP, ge=0, le=500)


class AskRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=1000)
    top_k: int = Field(3, ge=1, le=10)
    min_similarity: float = Field(0.35, ge=0.0, le=1.0)
    retrieve_only: bool = False


@app.get("/")
async def index() -> FileResponse:
    return FileResponse(TASK_DIR / "templates" / "index.html")


@app.get("/api/status")
async def api_status() -> dict[str, Any]:
    return {
        "service": "task-4-rag-assistant",
        "index": get_store_stats(),
        "embeddings": get_embedding_info(),
        "llm": get_llm_status(),
    }


@app.post("/api/ingest")
async def api_ingest(payload: IngestRequest) -> dict[str, Any]:
    try:
        return ingest_documents(
            chunk_size=payload.chunk_size,
            chunk_overlap=payload.chunk_overlap,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Ingestion failed: {exc}") from exc


@app.post("/api/ask")
async def api_ask(payload: AskRequest) -> dict[str, Any]:
    try:
        result = answer_question(
            query=payload.query,
            top_k=payload.top_k,
            min_similarity=payload.min_similarity,
            retrieve_only=payload.retrieve_only,
        )
        if not result.get("ok"):
            raise HTTPException(status_code=400, detail=result.get("error", "RAG query failed"))
        return result
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"RAG query failed: {exc}") from exc


@app.get("/api/logs")
async def api_logs(limit: int = 15) -> dict[str, Any]:
    if not LOG_FILE.exists():
        return {"logs": []}
    try:
        entries = json.loads(LOG_FILE.read_text(encoding="utf-8"))
        return {"logs": list(reversed(entries[-max(1, min(limit, 50)):]))}
    except json.JSONDecodeError:
        return {"logs": []}
