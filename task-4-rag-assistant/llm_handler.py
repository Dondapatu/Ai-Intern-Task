"""Grounded LLM answer generation for OpsFlo Task 4 (RAG Assistant).

Supports Gemini, OpenAI, Groq, and local Ollama via OpenAI-compatible HTTP API.
Applies strict grounding instructions to minimize hallucinations and refuses
out-of-domain questions cleanly when similarity is below threshold.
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
"""


@dataclass(frozen=True)
class LLMConfig:
    provider: str
    base_url: str
    api_key: str
    model: str


def resolve_llm_config() -> LLMConfig | None:
    """Resolve the active LLM provider from environment variables."""
    requested = os.getenv("LLM_PROVIDER", "auto").strip().lower()
    providers: dict[str, tuple[str, str, str]] = {
        "gemini": (
            "https://generativelanguage.googleapis.com/v1beta/openai",
            os.getenv("GEMINI_API_KEY", "").strip(),
            os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip(),
        ),
        "openai": (
            "https://api.openai.com/v1",
            os.getenv("OPENAI_API_KEY", "").strip(),
            os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip(),
        ),
        "groq": (
            "https://api.groq.com/openai/v1",
            os.getenv("GROQ_API_KEY", "").strip(),
            os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile").strip(),
        ),
        "ollama": (
            os.getenv("OLLAMA_BASE_URL", "http://localhost:11434/v1").strip().rstrip("/"),
            "ollama",
            os.getenv("OLLAMA_MODEL", "llama3.1").strip(),
        ),
    }

    if requested in providers:
        base_url, api_key, model = providers[requested]
        if requested != "ollama" and not api_key:
            return None
        return LLMConfig(provider=requested, base_url=base_url, api_key=api_key, model=model)

    for name in ("gemini", "openai", "groq"):
        base_url, api_key, model = providers[name]
        if api_key:
            return LLMConfig(provider=name, base_url=base_url, api_key=api_key, model=model)

    return None


def get_llm_status() -> dict[str, Any]:
    cfg = resolve_llm_config()
    if cfg is None:
        return {
            "configured": False,
            "provider": None,
            "model": None,
            "message": (
                "No LLM API key detected. Document ingestion and semantic retrieval work "
                "locally without a key; add GEMINI_API_KEY, OPENAI_API_KEY, GROQ_API_KEY, "
                "or LLM_PROVIDER=ollama in .env for LLM-generated answers."
            ),
        }
    return {
        "configured": True,
        "provider": cfg.provider,
        "model": cfg.model,
        "message": f"Connected via {cfg.provider} ({cfg.model}).",
    }


def _format_context(chunks: list[dict[str, Any]]) -> str:
    blocks = []
    for chunk in chunks:
        blocks.append(
            f"[Chunk {chunk['rank']} | Source: {chunk['source']} | "
            f"Similarity: {chunk['similarity_score']}]\n{chunk['text']}"
        )
    return "\n\n---\n\n".join(blocks)


def generate_grounded_answer(
    query: str,
    chunks: list[dict[str, Any]],
    has_relevant_context: bool,
) -> dict[str, Any]:
    """Generate an answer strictly grounded in retrieved chunks."""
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
                "LLM API key not configured — showing retrieved source chunks below. "
                "Configure GEMINI_API_KEY, OPENAI_API_KEY, GROQ_API_KEY, or Ollama in .env "
                "to synthesize natural-language answers."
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

    endpoint = f"{cfg.base_url}/chat/completions"
    resp = httpx.post(
        endpoint,
        headers={"Authorization": f"Bearer {cfg.api_key}", "Content-Type": "application/json"},
        json={"model": cfg.model, "messages": messages, "temperature": 0.0},
        timeout=45.0,
    )
    if resp.status_code >= 400:
        raise RuntimeError(f"LLM error ({cfg.provider} HTTP {resp.status_code}): {resp.text[:300]}")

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
