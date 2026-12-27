"""OpsFlo Task 2 — MCP Client + LLM Tool-Calling Orchestrator.

How the MCP flow works step by step:
1. Spawn server.py as a subprocess using MCP stdio transport.
2. Initialize the MCP ClientSession handshake.
3. Discover available tools and JSON input schemas dynamically (session.list_tools()).
4. Send the user prompt + discovered tool schemas to the LLM.
5. If the LLM returns tool_calls, forward each call to the MCP server
   (session.call_tool(name, arguments)).
6. Append tool results back to the conversation and let the LLM generate the
   final grounded answer.
7. Log every invocation, argument payload, result, and final response.

CLI examples:
    python client.py --list-tools
    python client.py --call calculator --args '{"expression": "5 * 2000"}'
    python client.py --ask "Show all high priority maintenance complaints."
    python client.py
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, AsyncIterator

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

TASK_DIR = Path(__file__).resolve().parent
SERVER_SCRIPT = TASK_DIR / "server.py"
LOG_FILE = TASK_DIR / "logs" / "mcp_execution_logs.json"

if str(TASK_DIR) not in sys.path:
    sys.path.insert(0, str(TASK_DIR))

from llm_handler import (  # noqa: E402
    chat_completion_with_tools,
    get_llm_status,
    mcp_tools_to_openai_schema,
    resolve_llm_config,
)

SYSTEM_PROMPT = """You are an industrial maintenance AI assistant connected to an MCP tool server.
Use the provided MCP tools whenever you need database records, file contents, or calculations.

Important rules:
1. For database questions, write read-only SELECT queries using `sql_query`. SQLite text comparisons are case-sensitive, so use `LOWER(column) = 'value'` (or `COLLATE NOCASE`) and exact Title Case values (e.g. `priority = 'High'`, `status = 'Open'`).
2. For maintenance manual or checklist questions, call `list_files` / `read_file`.
3. For downtime or arithmetic calculations, always call `downtime_cost` or `calculator` instead of computing mentally.
4. Ground your final answer strictly in the tool outputs. Never invent records or numbers.
5. If a tool returns an error or security block, explain it clearly to the user.
"""


def _append_log(entry: dict[str, Any]) -> None:
    """Append an execution trace entry to logs/mcp_execution_logs.json."""
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    existing: list[dict[str, Any]] = []
    if LOG_FILE.exists():
        try:
            existing = json.loads(LOG_FILE.read_text(encoding="utf-8"))
            if not isinstance(existing, list):
                existing = []
        except json.JSONDecodeError:
            existing = []
    existing.append(entry)
    LOG_FILE.write_text(json.dumps(existing, indent=2), encoding="utf-8")


@asynccontextmanager
async def connect_mcp_session() -> AsyncIterator[ClientSession]:
    """Launch server.py over stdio and yield an initialized MCP ClientSession."""
    server_params = StdioServerParameters(
        command=sys.executable,
        args=[str(SERVER_SCRIPT)],
        cwd=str(TASK_DIR),
    )
    async with stdio_client(server_params) as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()
            yield session


def _serialize_tool(tool: Any) -> dict[str, Any]:
    """Convert an MCP SDK Tool object into a JSON-serializable dictionary."""
    schema = (
        getattr(tool, "inputSchema", None)
        or getattr(tool, "input_schema", None)
        or {"type": "object", "properties": {}}
    )
    return {
        "name": tool.name,
        "description": tool.description or "",
        "inputSchema": schema,
    }


def _extract_tool_output(result: Any) -> Any:
    """Extract readable JSON or text from an MCP CallToolResult."""
    texts: list[str] = []
    for item in getattr(result, "content", []) or []:
        text = getattr(item, "text", None)
        if text is not None:
            texts.append(text)
    combined = "\n".join(texts).strip()
    if not combined:
        return {"ok": not bool(getattr(result, "isError", False)), "output": ""}
    try:
        return json.loads(combined)
    except json.JSONDecodeError:
        return {"ok": not bool(getattr(result, "isError", False)), "output": combined}


async def discover_tools() -> list[dict[str, Any]]:
    """Connect to the MCP server and return all dynamically discovered tools."""
    async with connect_mcp_session() as session:
        response = await session.list_tools()
        return [_serialize_tool(t) for t in response.tools]


async def call_mcp_tool(tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    """Invoke a single MCP tool directly over stdio and log the trace."""
    async with connect_mcp_session() as session:
        available = await session.list_tools()
        valid_names = {t.name for t in available.tools}
        if tool_name not in valid_names:
            raise ValueError(f"Unknown tool '{tool_name}'. Available tools: {sorted(valid_names)}")

        raw_result = await session.call_tool(tool_name, arguments=arguments)
        parsed_result = _extract_tool_output(raw_result)
        is_error = bool(getattr(raw_result, "isError", False))

        trace = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "mode": "direct_tool_call",
            "tool_name": tool_name,
            "arguments": arguments,
            "is_error": is_error,
            "result": parsed_result,
        }
        _append_log(trace)
        return trace


async def run_agent_query(user_query: str, max_steps: int = 5) -> dict[str, Any]:
    """Run the full MCP + LLM loop: discover tools -> LLM selects -> MCP executes -> answer."""
    llm_cfg = resolve_llm_config()
    if llm_cfg is None:
        return {
            "ok": False,
            "error": get_llm_status()["message"],
            "query": user_query,
            "tool_calls": [],
            "answer": None,
        }

    tool_trace: list[dict[str, Any]] = []

    async with connect_mcp_session() as session:
        discovered = await session.list_tools()
        mcp_tools = [_serialize_tool(t) for t in discovered.tools]
        openai_tools = mcp_tools_to_openai_schema(mcp_tools)

        messages: list[dict[str, Any]] = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_query},
        ]

        final_answer = ""
        for _step in range(max_steps):
            assistant_msg = await chat_completion_with_tools(messages, openai_tools, config=llm_cfg)
            tool_calls = assistant_msg.get("tool_calls") or []

            if not tool_calls:
                final_answer = (assistant_msg.get("content") or "").strip()
                break

            messages.append(
                {
                    "role": "assistant",
                    "content": assistant_msg.get("content") or "",
                    "tool_calls": tool_calls,
                }
            )

            for call in tool_calls:
                fn = call.get("function") or {}
                name = fn.get("name", "")
                raw_args = fn.get("arguments") or "{}"
                try:
                    parsed_args = json.loads(raw_args) if isinstance(raw_args, str) else dict(raw_args)
                except json.JSONDecodeError:
                    parsed_args = {}

                raw_result = await session.call_tool(name, arguments=parsed_args)
                tool_output = _extract_tool_output(raw_result)
                is_error = bool(getattr(raw_result, "isError", False))

                tool_trace.append(
                    {
                        "tool_name": name,
                        "arguments": parsed_args,
                        "is_error": is_error,
                        "result": tool_output,
                    }
                )
                messages.append(
                    {
                        "role": "tool",
                        "tool_call_id": call.get("id", name),
                        "content": json.dumps(tool_output),
                    }
                )
        else:
            final_answer = "Stopped after reaching the maximum number of tool-calling steps."

    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "mode": "llm_agent",
        "provider": llm_cfg.provider,
        "model": llm_cfg.model,
        "ok": True,
        "query": user_query,
        "tool_calls": tool_trace,
        "answer": final_answer,
    }
    _append_log(record)
    return record


def _print_json(data: Any) -> None:
    print(json.dumps(data, indent=2, ensure_ascii=False))


def main() -> None:
    parser = argparse.ArgumentParser(description="OpsFlo Task 2 — MCP Client & LLM Runner")
    parser.add_argument("--list-tools", action="store_true", help="Discover and print tools from server.py")
    parser.add_argument("--call", metavar="TOOL_NAME", help="Call a specific MCP tool directly")
    parser.add_argument("--args", default="{}", help="JSON arguments for --call")
    parser.add_argument("--ask", metavar="QUERY", help="Send a natural language query to the LLM + MCP client")
    args = parser.parse_args()

    if args.list_tools:
        tools = asyncio.run(discover_tools())
        _print_json({"tool_count": len(tools), "tools": tools})
        return

    if args.call:
        parsed_args = json.loads(args.args)
        result = asyncio.run(call_mcp_tool(args.call, parsed_args))
        _print_json(result)
        return

    if args.ask:
        result = asyncio.run(run_agent_query(args.ask))
        _print_json(result)
        return

    # Interactive mode
    print("OpsFlo Task 2 — MCP Client (type 'tools' to list tools, or 'exit' to quit)")
    print(f"LLM status: {get_llm_status()['message']}\n")
    while True:
        try:
            prompt = input("You > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nExiting.")
            break
        if not prompt:
            continue
        if prompt.lower() in {"exit", "quit"}:
            break
        if prompt.lower() == "tools":
            _print_json(asyncio.run(discover_tools()))
            continue
        result = asyncio.run(run_agent_query(prompt))
        if result.get("ok"):
            print(f"\nTools called: {len(result['tool_calls'])}")
            for tc in result["tool_calls"]:
                print(f"  - {tc['tool_name']}({json.dumps(tc['arguments'])})")
            print(f"\nAssistant > {result['answer']}\n")
        else:
            print(f"\nError > {result['error']}\n")


if __name__ == "__main__":
    main()
