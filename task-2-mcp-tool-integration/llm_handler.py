"""Groq LLM handler supporting native tool calling over Groq's OpenAI-compatible API.

Endpoint: https://api.groq.com/openai/v1/chat/completions
Reads GROQ_API_KEY and GROQ_MODEL from task-local .env or root .env.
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
    """Return non-sensitive metadata describing the Groq LLM configuration."""
    cfg = resolve_llm_config()
    if cfg is None:
        return {
            "configured": False,
            "provider": None,
            "model": None,
            "message": (
                "GROQ_API_KEY is not set. Copy .env.example to .env and add your Groq API key. "
                "Direct MCP tool testing works without an API key."
            ),
        }
    return {
        "configured": True,
        "provider": cfg.provider,
        "model": cfg.model,
        "message": f"Connected to Groq ({cfg.model}).",
    }


def mcp_tools_to_openai_schema(mcp_tools: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Convert MCP tool descriptors into OpenAI-compatible function tool schemas."""
    return [
        {
            "type": "function",
            "function": {
                "name": tool["name"],
                "description": tool.get("description") or "",
                "parameters": tool.get("inputSchema") or {"type": "object", "properties": {}},
            },
        }
        for tool in mcp_tools
    ]


async def chat_completion_with_tools(
    messages: list[dict[str, Any]],
    tools: list[dict[str, Any]],
    config: LLMConfig | None = None,
    timeout: float = 45.0,
) -> dict[str, Any]:
    """Send a chat completion request with MCP tool schemas to Groq."""
    cfg = config or resolve_llm_config()
    if cfg is None:
        raise RuntimeError(get_llm_status()["message"])

    endpoint = f"{cfg.base_url}/chat/completions"
    headers = {
        "Authorization": f"Bearer {cfg.api_key}",
        "Content-Type": "application/json",
    }
    payload: dict[str, Any] = {
        "model": cfg.model,
        "messages": messages,
        "temperature": 0.1,
    }
    if tools:
        payload["tools"] = tools
        payload["tool_choice"] = "auto"

    async with httpx.AsyncClient(timeout=timeout) as client:
        response = await client.post(endpoint, headers=headers, json=payload)

    if response.status_code >= 400:
        raise RuntimeError(f"Groq request failed (HTTP {response.status_code}): {response.text[:400]}")

    data = response.json()
    choices = data.get("choices") or []
    if not choices:
        raise RuntimeError(f"Groq returned empty choices payload: {data}")
    return choices[0]["message"]
