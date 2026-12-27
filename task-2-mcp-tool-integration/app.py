"""FastAPI web interface for OpsFlo Task 2 (MCP Server + Tool Integration).

Provides a clean HTML/CSS dashboard that sits on top of the real MCP stdio client
(`client.py` -> `server.py`), letting reviewers inspect discovered tool schemas,
invoke MCP tools directly, and run LLM-driven natural-language queries.

Run:
    uvicorn app:app --reload --port 8002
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

from client import LOG_FILE, call_mcp_tool, discover_tools, run_agent_query  # noqa: E402
from llm_handler import get_llm_status  # noqa: E402

app = FastAPI(title="OpsFlo Task 2 — MCP Server & Client Studio", version="1.0.0")
app.mount("/static", StaticFiles(directory=str(TASK_DIR / "static")), name="static")


class AskRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=1000)


class ToolCallRequest(BaseModel):
    tool_name: str = Field(..., min_length=1)
    arguments: dict[str, Any] = Field(default_factory=dict)


@app.get("/")
async def index() -> FileResponse:
    return FileResponse(TASK_DIR / "templates" / "index.html")


@app.get("/api/status")
async def api_status() -> dict[str, Any]:
    return {"service": "task-2-mcp-tool-integration", "llm": get_llm_status()}


@app.get("/api/tools")
async def api_tools() -> dict[str, Any]:
    try:
        tools = await discover_tools()
        return {"ok": True, "tool_count": len(tools), "tools": tools}
    except Exception as exc:  # pragma: no cover - runtime guard
        raise HTTPException(status_code=500, detail=f"MCP discovery failed: {exc}") from exc


@app.post("/api/call-tool")
async def api_call_tool(payload: ToolCallRequest) -> dict[str, Any]:
    try:
        return await call_mcp_tool(payload.tool_name, payload.arguments)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"MCP tool execution failed: {exc}") from exc


@app.post("/api/ask")
async def api_ask(payload: AskRequest) -> dict[str, Any]:
    try:
        return await run_agent_query(payload.query)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"LLM + MCP execution failed: {exc}") from exc


@app.get("/api/logs")
async def api_logs(limit: int = 15) -> dict[str, Any]:
    if not LOG_FILE.exists():
        return {"logs": []}
    try:
        entries = json.loads(LOG_FILE.read_text(encoding="utf-8"))
        return {"logs": list(reversed(entries[-max(1, min(limit, 50)):]))}
    except json.JSONDecodeError:
        return {"logs": []}
