"""Provider-agnostic LLM handler supporting native tool calling over HTTP.

All four supported providers expose an OpenAI-compatible /chat/completions API:
- Google Gemini (https://generativelanguage.googleapis.com/v1beta/openai)
- OpenAI        (https://api.openai.com/v1)
- Groq          (https://api.groq.com/openai/v1)
- Ollama local  (http://localhost:11434/v1)

This avoids heavy SDK version conflicts while showing the exact wire protocol
for LLM tool calling (messages + tools JSON schemas + tool_calls loop).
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

# Load task-local .env first, then root .env without overriding explicit env vars.
load_dotenv(TASK_DIR / ".env", override=False)
load_dotenv(ROOT_DIR / ".env", override=False)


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
            "ollama",  # Ollama does not validate API keys locally.
            os.getenv("OLLAMA_MODEL", "llama3.1").strip(),
        ),
    }

    if requested in providers:
        base_url, api_key, model = providers[requested]
        if requested != "ollama" and not api_key:
            return None
        return LLMConfig(provider=requested, base_url=base_url, api_key=api_key, model=model)

    # Auto mode: pick the first cloud provider with a real API key.
    for name in ("gemini", "openai", "groq"):
        base_url, api_key, model = providers[name]
        if api_key:
            return LLMConfig(provider=name, base_url=base_url, api_key=api_key, model=model)

    return None


def get_llm_status() -> dict[str, Any]:
    """Return non-sensitive metadata describing the active LLM configuration."""
    cfg = resolve_llm_config()
    if cfg is None:
        return {
            "configured": False,
            "provider": None,
            "model": None,
            "message": (
                "No LLM API key detected. Copy .env.example to .env and set "
                "GEMINI_API_KEY, OPENAI_API_KEY, GROQ_API_KEY, or LLM_PROVIDER=ollama. "
                "Direct MCP tool testing works without an API key."
            ),
        }
    return {
        "configured": True,
        "provider": cfg.provider,
        "model": cfg.model,
        "message": f"Connected via {cfg.provider} ({cfg.model}).",
    }


def mcp_tools_to_openai_schema(mcp_tools: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Convert MCP tool descriptors into OpenAI-compatible function tool schemas."""
    formatted: list[dict[str, Any]] = []
    for tool in mcp_tools:
        formatted.append(
            {
                "type": "function",
                "function": {
                    "name": tool["name"],
                    "description": tool.get("description") or "",
                    "parameters": tool.get("inputSchema") or {"type": "object", "properties": {}},
                },
            }
        )
    return formatted


async def chat_completion_with_tools(
    messages: list[dict[str, Any]],
    tools: list[dict[str, Any]],
    config: LLMConfig | None = None,
    timeout: float = 45.0,
) -> dict[str, Any]:
    """Send a chat completion request with MCP tool definitions."""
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
        raise RuntimeError(
            f"LLM request failed ({cfg.provider} HTTP {response.status_code}): {response.text[:400]}"
        )

    data = response.json()
    choices = data.get("choices") or []
    if not choices:
        raise RuntimeError(f"LLM returned empty choices payload: {data}")
    return choices[0]["message"]
