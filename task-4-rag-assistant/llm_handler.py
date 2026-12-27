"""Grounded LLM answer generation using Groq for OpsFlo Task 4 (RAG Assistant).

Applies strict grounding instructions to minimize hallucinations and refuses
out-of-domain questions cleanly when cosine similarity is below threshold.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx
from dotenv import load_dotenv

TASK_DIR = Path(__file__).resolve().parent
ROOT_DIR = TASK_DIR.parent

load_dotenv(TASK_DIR / ".env", override=False)
load_dotenv(ROOT_DIR / ".env", override=False)

GROQ_BASE_URL = "https://api.groq.com/openai/v1"
DEFAULT_GROQ_MODEL = "openai/gpt-oss-120b"

REFUSAL_MESSAGE = (
    "Sufficient information is not available in the maintenance knowledge base "
    "to answer this question."
)

SYSTEM_PROMPT = """You are an industrial maintenance RAG assistant.
Answer the user's question using ONLY the provided context chunks below.
Rules:
1. Never use outside knowledge or guess facts not present in the context.
2. Cite the source filename(s) in parentheses when answering, e.g. (maintenance_manual.txt).
3. If the answer is not fully supported by the provided context, respond exactly with:
   "Sufficient information is not available in the maintenance knowledge base to answer this question."
4. Keep the answer concise, structured, and practical for maintenance technicians.
5. Every step, cause, condition, and value must be stated in the context and traceable to
   a cited file. Before answering, delete any item you cannot cite. Do not end a procedure
   with a check, test, or record-keeping step unless the context lists that step, and do
   not add explanations or closing summaries, even if they are common good practice.
"""


@dataclass(frozen=True)
class LLMConfig:
    provider: str
    base_url: str
    api_key: str
    model: str


def resolve_llm_config() -> LLMConfig | None:
    """Resolve Groq configuration from environment variables."""
    api_key = os.getenv("GROQ_API_KEY", "").strip()
    if not api_key or api_key == "your_groq_api_key_here":
        return None
    model = os.getenv("GROQ_MODEL", DEFAULT_GROQ_MODEL).strip() or DEFAULT_GROQ_MODEL
    return LLMConfig(provider="groq", base_url=GROQ_BASE_URL, api_key=api_key, model=model)


def get_llm_status() -> dict[str, Any]:
    cfg = resolve_llm_config()
    if cfg is None:
        return {
            "configured": False,
            "provider": None,
            "model": None,
            "message": (
                "GROQ_API_KEY is not set. Copy .env.example to .env and add your Groq API key "
                "for synthesized answers. Document ingestion and retrieval work locally."
            ),
        }
    return {
        "configured": True,
        "provider": cfg.provider,
        "model": cfg.model,
        "message": f"Connected to Groq ({cfg.model}).",
    }


def _format_context(chunks: list[dict[str, Any]]) -> str:
    blocks = [
        f"[Chunk {chunk['rank']} | Source: {chunk['source']} | "
        f"Similarity: {chunk['similarity_score']}]\n{chunk['text']}"
        for chunk in chunks
    ]
    return "\n\n---\n\n".join(blocks)


def generate_grounded_answer(
    query: str,
    chunks: list[dict[str, Any]],
    has_relevant_context: bool,
) -> dict[str, Any]:
    """Generate an answer strictly grounded in retrieved chunks via Groq."""
    if not has_relevant_context or not chunks:
        return {
            "ok": True,
            "grounded": True,
            "refused": True,
            "provider": "threshold-guard",
            "model": "min-similarity-filter",
            "answer": REFUSAL_MESSAGE,
        }

    cfg = resolve_llm_config()
    if cfg is None:
        return {
            "ok": True,
            "grounded": True,
            "refused": False,
            "provider": "retrieval-only",
            "model": None,
            "answer": (
                "GROQ_API_KEY not configured — showing retrieved source chunks below. "
                "Add GROQ_API_KEY to .env to synthesize natural-language answers."
            ),
        }

    context_text = _format_context(chunks)
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {
            "role": "user",
            "content": f"Context:\n{context_text}\n\nQuestion:\n{query}",
        },
    ]

    resp = httpx.post(
        f"{cfg.base_url}/chat/completions",
        headers={"Authorization": f"Bearer {cfg.api_key}", "Content-Type": "application/json"},
        json={"model": cfg.model, "messages": messages, "temperature": 0.0},
        timeout=45.0,
    )
    if resp.status_code >= 400:
        raise RuntimeError(f"Groq error (HTTP {resp.status_code}): {resp.text[:300]}")

    answer = resp.json()["choices"][0]["message"]["content"].strip()
    refused = "sufficient information is not available" in answer.lower()
    return {
        "ok": True,
        "grounded": True,
        "refused": refused,
        "provider": cfg.provider,
        "model": cfg.model,
        "answer": answer,
    }
